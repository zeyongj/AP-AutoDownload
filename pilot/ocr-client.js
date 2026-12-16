// This module is decrypted only after opt-in. Pixels go to one local worker.
// A fresh worker is started on the next request after an error or timeout.
function failed() {
  return Object.assign(new Error('Local recognition unavailable'), {code: 'OCR'})
}

export async function createOCR({worker: source, wasm, models}) {
  let worker, pending
  function terminate() {
    worker?.terminate()
    worker = undefined
    pending?.(null)
  }
  function request(message, transfer = []) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(terminate, 45000)
      const finish = reply => {
        if (finish !== pending) return
        clearTimeout(timer)
        pending = undefined
        if (!reply?.ok) {
          terminate()
          reject(failed())
        } else resolve(reply)
      }
      pending = finish
      worker.onmessage = event => finish(event.data)
      worker.onerror = event => {
        event.preventDefault()
        finish(null)
      }
      worker.onmessageerror = () => finish(null)
      try { worker.postMessage(message, transfer) } catch { finish(null) }
    })
  }
  async function start() {
    const url = URL.createObjectURL(new Blob([source], {type: 'text/javascript'}))
    try {
      worker = new Worker(url)
      await request({op: 'init', wasm, models})
    } catch {
      terminate()
      throw failed()
    } finally { URL.revokeObjectURL(url) }
  }
  async function recognize(canvas) {
    const {width, height} = canvas
    if (pending || !width || !height || width * height > 4500000) throw failed()
    if (!worker) await start()
    const rgba = canvas.getContext('2d').getImageData(0, 0, width, height).data
    const {text, confidence} = await request({op: 'page', width, height, rgba}, [rgba.buffer])
    if (typeof text !== 'string' || !Number.isInteger(confidence) ||
        confidence < 0 || confidence > 100) throw failed()
    return {text, confidence}
  }
  await start()
  recognize.terminate = terminate
  return recognize
}
