// All sources are bytes from the selected message. Only flattened pixels enter the new PDF.
import { getDocument, GlobalWorkerOptions, PDFWorker } from 'pdfjs-dist/build/pdf.mjs'
import { PDFDocument, rgb } from 'pdf-lib'
import jbig2 from 'pdfjs-dist/wasm/jbig2.wasm'
import openjpeg from 'pdfjs-dist/wasm/openjpeg.wasm'

// Many office scanners use monochrome CCITT or JBIG2. Serve the two PDF.js
// decoders from the sealed build, without fetching auxiliary files or URLs.
const characterMaps = typeof __OFFLINE_CMAPS__ === 'undefined' ? {} : __OFFLINE_CMAPS__

function resourcesFor(source) {
  return class EmbeddedResources {
    async fetch({ kind, filename }) {
      // A missing CMap can otherwise produce a blank CJK page even when
      // rendering resolves successfully. Remember it on this source only.
      if (kind === 'cMapUrl') {
        if (Object.hasOwn(characterMaps, filename)) {
          return Uint8Array.from(atob(characterMaps[filename]), c => c.charCodeAt(0))
        }
        source.missingMap = true
      }
      if (kind === 'wasmUrl' && filename === 'jbig2.wasm') return jbig2.slice()
      if (kind === 'wasmUrl' && filename === 'openjpeg.wasm') return openjpeg.slice()
      throw error('PDF')
    }
  }
}

const MAX_PAGES = 80, MAX_PIXELS = 25_000_000, MAX_BYTES = 128 * 1024 ** 2
class RenderError extends Error {
  constructor(code) { super(code); this.code = code }
}
const error = code => new RenderError(code)

function check(ok, code = 'LIMIT') {
  if (!ok) throw error(code)
}

async function bounded(operation, ms = 30000) {
  let timer
  try {
    return await Promise.race([
      operation,
      new Promise((_, reject) => { timer = setTimeout(() => reject(error('TIMEOUT')), ms) })
    ])
  } finally {
    clearTimeout(timer)
  }
}

// Inspect static formats before decoding. Avoid rendering an SVG or only the first
// frame of an animated document. A skipped inline logo must fit the local size rule.
function imageType(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const tag = pos => String.fromCharCode(...bytes.subarray(pos, pos + 4))
  function accept(mime, w, h) {
    check(w > 0 && h > 0 && w * h <= MAX_PIXELS && Math.max(w, h) <= 16384)
    return new Blob([bytes], { type: 'image/' + mime })
  }
  if (tag(0) === '\x89PNG' && tag(12) === 'IHDR') {
    for (let i = 8; i + 12 <= bytes.length; i += 12 + view.getUint32(i)) {
      check(tag(i + 4) !== 'acTL', 'IMAGE')
      if (tag(i + 4) === 'IDAT') break
    }
    return accept('png', view.getUint32(16), view.getUint32(20))
  }
  if (bytes[0] === 0xff && bytes[1] === 0xd8) {
    for (let i = 2; i + 9 <= bytes.length && bytes[i] === 0xff;) {
      while (bytes[i] === 0xff) ++i
      const marker = bytes[i++]
      if (marker >= 0xc0 && marker <= 0xc3) {
        return accept('jpeg', view.getUint16(i + 5), view.getUint16(i + 3))
      }
      const size = view.getUint16(i)
      check(size >= 2 && marker !== 0xda, 'IMAGE')
      i += size
    }
  }
  if (tag(0) === 'RIFF' && tag(8) === 'WEBP') {
    if (tag(12) === 'VP8X' && !(bytes[20] & 2)) {
      const dimension = i => view.getUint16(i, true) + (bytes[i + 2] << 16) + 1
      return accept('webp', dimension(24), dimension(27))
    }
    if (tag(12) === 'VP8 ') return accept('webp', view.getUint16(26, true) & 16383, view.getUint16(28, true) & 16383)
    if (tag(12) === 'VP8L') {
      const dims = view.getUint32(21, true)
      return accept('webp', (dims & 16383) + 1, ((dims >>> 14) & 16383) + 1)
    }
  }
  if (tag(0) === 'GIF8') {
    const palette = flags => (flags & 128) ? 6 << (flags & 7) : 0
    let frames = 0
    for (let i = 13 + palette(bytes[10]); i < bytes.length;) {
      if (bytes[i] === 0x3b && frames === 1) {
        return accept('gif', view.getUint16(6, true), view.getUint16(8, true))
      }
      if (bytes[i] === 0x21) i += 2
      else if (bytes[i] === 0x2c && ++frames === 1) {
        check(view.getUint16(i + 5, true) * view.getUint16(i + 7, true) <= MAX_PIXELS)
        i += 11 + palette(bytes[i + 9])
      } else throw error('IMAGE')
      while (bytes[i]) i += 1 + bytes[i]
      ++i
    }
  }
  if (tag(0).startsWith('BM') && view.getUint32(14, true) >= 40) {
    return accept('bmp', view.getInt32(18, true), Math.abs(view.getInt32(22, true)))
  }
  throw error('IMAGE')
}

async function bitmap(blob) {
  return bounded(createImageBitmap(blob, { imageOrientation: 'from-image' }))
}

function surface(width, height) {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d', { alpha: false })
  check(ctx, 'LIMIT')
  ctx.fillStyle = 'white'
  ctx.fillRect(0, 0, width, height)
  return ctx
}

function fit(width, height, scale) {
  check(Number.isFinite(width) && Number.isFinite(height) && width > 0 && height > 0)
  const factor = Math.min(scale, 2340 / Math.max(width, height), Math.sqrt(4_480_000 / (width * height)))
  const w = Math.ceil(width * factor), h = Math.ceil(height * factor)
  check(w >= 1 && h >= 1 && w * h <= 4_500_000)
  return [w, h, factor]
}

async function drawSource(source, index, append) {
  if (source.image) {
    const im = await bitmap(source.image)
    try {
      const [w, h] = fit(im.width, im.height, 1)
      const ctx = surface(w, h)
      ctx.drawImage(im, 0, 0, w, h)
      await append(ctx.canvas)
    } finally {
      im.close()
    }
    return
  }
  const page = await bounded(source.pdf.getPage(index))
  const base = page.getViewport({ scale: 1 })
  const [w, h, scale] = fit(base.width, base.height, 3)
  const canvas = surface(w, h).canvas
  const task = page.render({ canvas, viewport: page.getViewport({ scale }), background: '#fff' })
  try {
    await bounded(task.promise)
    check(!source.missingMap, 'PDF')
    // PDF.js can complete a render with a null image object after a decoder
    // failure. Never pass along a page with omitted scanned evidence.
    for (const objects of [page.objs, page.commonObjs]) {
      for (const [, data] of objects) check(data != null, 'PDF')
    }
    await append(canvas)
  } finally {
    task.cancel()
    page.cleanup()
    canvas.width = 0
  }
}

// Preserve PDF line boundaries and large column gaps. In particular, an expense
// description and the receipt reference on its right are independent fields.
async function extract(page) {
  const { items } = await bounded(page.getTextContent())
  let previous, text = ''
  for (const item of items) {
    if (previous && item.str.trim()) {
      const gap = item.transform[4] - previous.transform[4] - previous.width
      const em = Math.max(previous.height, item.height, 1)
      if (Math.abs(item.transform[5] - previous.transform[5]) > em * 0.6 || gap > em * 1.8) {
        text += '\n'
      } else if (gap > em * 0.2 && !text.endsWith(' ')) text += ' '
    }
    text += item.str
    if (item.str.trim()) previous = item
    if (item.hasEOL) {
      previous = null
      text += '\n'
    }
    check(text.length <= 110000)
  }
  return text.trim()
}

function *wrap(ctx, paragraph, width) {
  if (!paragraph) { yield ''; return }
  const chars = Array.from(paragraph)
  for (let at = 0; at < chars.length;) {
    // Cap the look-ahead even on a very long unbroken URL.
    let lo = 1, hi = Math.min(256, chars.length - at)
    while (lo < hi) {
      const count = Math.ceil((lo + hi) / 2)
      if (ctx.measureText(chars.slice(at, at + count).join('')).width <= width) lo = count
      else hi = count - 1
    }
    if (at + lo < chars.length) {
      for (let i = lo; i > lo / 2; --i) {
        if (chars[at + i - 1] === ' ') { lo = i; break }
      }
    }
    yield chars.slice(at, at + lo).join('')
    at += lo
  }
}

async function drawEmail(mail, mode, append, artwork, title = 'SOURCE EMAIL') {
  const fields = ['From', 'To', 'Cc', 'Date', 'Subject', 'Message-ID']
  const lines = fields.filter(k => mail.headers[k]).map(k => k + ': ' + mail.headers[k])
  if (lines.length) lines.push('')
  check(lines.join('').length <= 21000 && mail.body.length <= 180000)
  const source = lines.join('\n') + '\n' + (mail.body || '[No message body]')
  const express = mode === 'express'
  const font = 'Arial, "PingFang SC", "Microsoft YaHei", sans-serif'
  let sheet = 0, ctx, y
  function startPage() {
    check(++sheet <= MAX_PAGES)
    ctx = surface(1530, 1980)
    ctx.scale(2.5, 2.5)
    ctx.fillStyle = express ? '#9c3805' : '#115f5d'
    ctx.font = 'bold 11px ' + font
    ctx.fillText(title + '   /   Auto Download' + (express ? '   /   EXPRESS · UNVERIFIED' : ''), 42, 41)
    ctx.textAlign = 'right'
    ctx.fillText(String(sheet), 570, 41)
    ctx.textAlign = 'left'
    ctx.fillRect(42, 53, 528, 1)
    ctx.fillStyle = '#152c43'
    ctx.font = '10.5px ' + font
    y = 76
  }
  // Position a referenced banner at its own [cid:...] paragraph. HTML-only
  // references have no text position, so retain them at the end of this email.
  const unplaced = new Set(artwork)
  async function drawInline(item) {
    const im = await bitmap(item.blob)
    try {
      const scale = Math.min(0.75, 526 / im.width, 126 / im.height)
      const height = im.height * scale
      if (y + height + 13 > 750) { await append(ctx.canvas); startPage() }
      ctx.save()
      ctx.font = 'bold 9px ' + font
      ctx.fillStyle = '#53697c'
      ctx.fillText('INLINE IMAGE ' + item.number, 42, y)
      ctx.drawImage(im, 42, y + 7, im.width * scale, height)
      ctx.restore()
      y += height + 26
      unplaced.delete(item)
    } finally { im.close() }
  }
  startPage()
  let previousBlank = false
  for (let paragraph of source.replaceAll('\t', '    ').split(/\r\n?|\n|\u2028|\u2029/)) {
    if (artwork) {
      if (!paragraph.trim()) {
        if (!previousBlank) y += 7
        previousBlank = true
        continue
      }
      previousBlank = false
      const cid = /^\[cid:([^\]]+)\]$/i.exec(paragraph.trim())
      const item = cid && artwork.find(a => a.cid === cid[1])
      if (item && unplaced.has(item)) { await drawInline(item); continue }
      if (item) paragraph = '[See inline image ' + item.number + ']'
    }
    for (const line of wrap(ctx, paragraph, 526)) {
      if (y > 750) { await append(ctx.canvas); startPage() }
      ctx.fillText(line, 42, y)
      y += 15
    }
  }
  for (const item of unplaced) await drawInline(item)
  await append(ctx.canvas)
}

async function assemble(ids, lookup, mail, mode, label, artwork) {
  check(['express', 'invoice', 'reviewed'].includes(mode), 'INCOMPLETE')
  check(Array.isArray(ids) && ids.length && new Set(ids).size === ids.length &&
    ids.every(id => lookup.has(id)), 'INCOMPLETE')
  // Each invoice has its own page group. Claims still require every page,
  // in original order for Express. The label comes from the screened planner.
  const splitInvoice = mode === 'invoice' || (mode === 'express' && label === 'INVOICE')
  if (mail.thread) check(artwork && mode === 'express' && splitInvoice, 'INCOMPLETE')
  if (!splitInvoice) {
    check(ids.length === lookup.size, 'INCOMPLETE')
    if (mode === 'express') check(ids.every((id, i) => id === i + 1), 'INCOMPLETE')
  }
  const pdf = await PDFDocument.create()
  pdf.setCreator('Auto Download')
  pdf.setTitle(mode === 'express' ? 'EXPRESS · UNVERIFIED' : 'Auto Download')
  let total = 0
  async function append(canvas) {
    const { width, height } = canvas
    try {
      if (mail.thread) check(pdf.getPageCount() < MAX_PAGES)
      const blob = await bounded(new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.94)))
      check(blob?.size && (total += blob.size) <= MAX_BYTES)
      const image = await pdf.embedJpg(await blob.arrayBuffer())
      const scale = Math.min(612 / Math.min(width, height), 792 / Math.max(width, height))
      const footer = mode === 'express' ? 20 : 0
      const page = pdf.addPage([width * scale, height * scale + footer])
      page.drawImage(image, { width: width * scale, height: height * scale, x: 0, y: footer })
      if (footer) page.drawText('EXPRESS - UNVERIFIED', {
        x: 5, y: 7, size: Math.min(9, width * scale / 16), color: rgb(0.6, 0.2, 0.03)
      })
    } finally {
      canvas.width = 0
    }
  }
  for (const id of ids) {
    const { source, index, blank } = lookup.get(id)
    if (mail.thread && blank) continue
    await drawSource(source, index, append)
  }
  if (mail.thread) {
    check(pdf.getPageCount() > 0, 'INCOMPLETE')
    await drawEmail(mail.thread, mode, append, artwork.thread, 'ATTACHED EMAIL')
  }
  await drawEmail(mail, mode, append, artwork?.body)
  const bytes = await pdf.save()
  check(bytes.length <= MAX_BYTES)
  return { bytes, pages: pdf.getPageCount() }
}

// A weak native text layer must remain reviewable even when OCR produces a
// convincing number. Preserve the original sparse text for warning checks.
async function readScan(source, index, recognize, record) {
  await drawSource(source, index, async canvas => {
    try {
      const {text, confidence} = await recognize(canvas)
      check(typeof text === 'string' && Number.isInteger(confidence) &&
        confidence >= 0 && confidence <= 100, 'OCR')
      record.ocrUsed = true
      record.ocrConfidence = confidence
      record.ocrUncertain = confidence < 70 || text.replace(/[^\p{L}\p{N}]/gu, '').length < 8
      if (text && text !== record.text) {
        record.text = [record.text, text].filter(Boolean).join('\n')
      }
    } catch { throw error('OCR') }
    finally { canvas.width = 0 }
  })
}

// Use the full output resolution. Even one non-white pixel could be evidence.
function allWhite(canvas) {
  const ctx = canvas.getContext('2d')
  const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data
  check(!ctx.isContextLost?.(), 'PDF')
  const words = new Uint32Array(pixels.buffer, pixels.byteOffset, pixels.byteLength / 4)
  for (let i = 0; i < words.length; i++) if (words[i] !== 0xffffffff) return false
  return true
}

export async function inspect(attachments, express = false, recognize = null, thread = false) {
  const pages = [], lookup = new Map(), tasks = []
  const artwork = thread ? { thread: [], body: [] } : undefined
  let worker, closed = false, inputSize = 0, textSize = 0, scans = 0
  async function close() {
    if (closed) return
    closed = true
    lookup.clear()
    try {
      await bounded(Promise.allSettled(tasks.map(task => task.destroy())), 3000)
    } finally {
      worker?.destroy()
    }
  }
  async function build(ids, mail, mode, label) {
    check(!closed, 'INCOMPLETE')
    try {
      return await assemble(ids, lookup, mail, mode, label, artwork)
    } catch (e) {
      throw e instanceof RenderError ? e : error('PDF')
    }
  }
  async function preview(id, target) {
    check(!closed && lookup.has(id), 'INCOMPLETE')
    const { source, index } = lookup.get(id)
    await drawSource(source, index, async canvas => {
      try {
        target.width = canvas.width
        target.height = canvas.height
        target.getContext('2d', {alpha: false}).drawImage(canvas, 0, 0)
      } finally { canvas.width = 0 }
    })
  }
  let failure = 'PDF'
  try {
    check(Array.isArray(attachments) && attachments.length <= 60)
    const seen = new Set()
    for (const { bytes, type, part, file, sha, inline, embedded, cid } of attachments) {
      check(!seen.has(part) && Number.isInteger(part) && part > 0, 'INCOMPLETE')
      seen.add(part)
      check(bytes instanceof Uint8Array && bytes.length > 0, 'INCOMPLETE')
      check((inputSize += bytes.length) <= 32 * 1024 ** 2)
      const source = {}
      if (type === 'pdf') {
        failure = 'PDF'
        if (!worker) {
          check(window.pdfWorkerURL?.startsWith('blob:'), failure)
          GlobalWorkerOptions.workerSrc = window.pdfWorkerURL
          worker = new PDFWorker({ verbosity: 0 })
          await bounded(worker.promise)
        }
        const task = getDocument({
          worker, data: bytes.slice(), verbosity: 0, stopAtErrors: true,
          disableWorkerRendering: true, useWorkerFetch: false, BinaryDataFactory: resourcesFor(source),
          maxImageSize: MAX_PIXELS, canvasMaxAreaInBytes: 64 * 1024 ** 2
        })
        tasks.push(task)
        source.pdf = await bounded(task.promise)
        check(source.pdf.numPages > 0, 'PDF')
      } else {
        failure = 'IMAGE'
        check(type === 'image', failure)
        source.image = imageType(bytes)
        const im = await bitmap(source.image)
        const { width, height } = im
        im.close()
        check(width * height <= MAX_PIXELS)
        // Only a referenced inline graphic in this particular message can
        // travel with its text. Photos and ordinary attachments remain pages.
        if (artwork && inline && cid && (embedded === 'body' || embedded === 'thread')
            && width <= 1024 && height <= 256 && width >= 2 * height) {
          const group = artwork[embedded]
          group.push({ cid, blob: source.image, number: group.length + 1 })
          continue
        }
        if (inline && Math.max(width, height) <= 460 && Math.min(width, height) <= 145) continue
      }
      const count = source.pdf?.numPages ?? 1
      check(pages.length + count <= MAX_PAGES)
      for (let page = 1; page <= count; ++page) {
        let text = ''
        if (source.pdf && !express) {
          const original = await bounded(source.pdf.getPage(page))
          try { text = await extract(original) } finally { original.cleanup() }
        }
        const id = pages.length + 1
        const ocr = text.replace(/[^\p{L}\p{N}]/gu, '').length < 26 || (text.match(/\ufffd/g) || []).length > 8
        const record = { id, part, file, page, text, ocr, sha, image: !!source.image }
        if (thread && source.pdf && page > 1 && !express && !text) {
          await drawSource(source, page, canvas => {
            if (allWhite(canvas)) record.blank = true
          })
        }
        if (!express && recognize && ocr) {
          // Bound work per EML without dropping attachment pages or evidence.
          if (scans++ < 8) await readScan(source, page, recognize, record)
          else record.ocrSkipped = true
        }
        check(record.text.length <= 110000 && (textSize += record.text.length) <= 2_000_000)
        pages.push(record)
        lookup.set(id, { source, index: page, blank: record.blank })
      }
    }
    return { pages, build, preview, close }
  } catch (e) {
    await close()
    throw e instanceof RenderError ? e : error(failure)
  }
}
