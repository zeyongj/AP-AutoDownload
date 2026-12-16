// Runs only inside the dedicated blob worker assembled by ocr-build.mjs.
// The core takes a wasmBinary and a memory filesystem. No CDN or disk cache.
const blocked = () => { throw Error('Local OCR only') }
self.fetch = self.importScripts = self.XMLHttpRequest = self.WebSocket = self.EventSource = blocked

let core, api

function unpack(base64) {
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(base64)
  const raw = atob(base64)
  const out = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; ++i) out[i] = raw.charCodeAt(i)
  return out
}

async function initialize({wasm, models}) {
  core = await TesseractCore({wasmBinary: unpack(wasm), print() {}, printErr() {}})
  for (const language of ['eng', 'chi_sim']) {
    const compressed = new Blob([unpack(models[language])])
    const stream = compressed.stream().pipeThrough(new DecompressionStream('gzip'))
    const bytes = new Uint8Array(await new Response(stream).arrayBuffer())
    core.FS.writeFile(language + '.traineddata', bytes)
  }
  api = new core.TessBaseAPI()
  if (api.Init(null, 'chi_sim+eng', 1) !== 0) throw Error()
  api.SetPageSegMode(3) // Automatic layout without an orientation model.
}

function readPage({width, height, rgba}) {
  const n = width * height
  if (!api || !Number.isInteger(width) || !Number.isInteger(height) ||
      width <= 0 || height <= 0 || n > 4500000 ||
      !(rgba instanceof Uint8ClampedArray) || rgba.length !== n * 4) throw Error()
  // The renderer has already flattened transparency onto an opaque white page.
  const offset = core._malloc(n)
  if (!offset) throw Error()
  try {
    const grey = core.HEAPU8.subarray(offset, offset + n)
    for (let i = 0, j = 0; i < n; ++i, j += 4) {
      grey[i] = (77 * rgba[j] + 150 * rgba[j+1] + 29 * rgba[j+2]) >> 8
    }
    api.SetImage(offset, width, height, 1, width)
    api.SetSourceResolution(216)
    if (api.Recognize(null) !== 0) throw Error()
    // OCR often inserts spaces inside Chinese keywords. Keep line breaks,
    // Latin word boundaries and numeric fields intact.
    const text = api.GetUTF8Text().trim().replace(/(\p{Script=Han})[ \t]+(?=\p{Script=Han})/gu, '$1')
    if (text.length > 110000) throw Error()
    return {text, confidence: text ? api.MeanTextConf() : 0}
  } finally {
    api.Clear()
    core.HEAPU8.fill(0, offset, offset + n)
    core._free(offset)
  }
}

self.onmessage = async ({data}) => {
  try {
    if (data.op === 'init') {
      await initialize(data)
      self.postMessage({ok: true})
    } else if (data.op === 'page') {
      self.postMessage({ok: true, ...readPage(data)})
    } else throw Error()
  } catch {
    // Neither native diagnostics nor document contents belong in a log.
    self.postMessage({ok: false})
  }
}
