// Static invoice pages preserve native text. Other documents are flattened
// through the local renderer before they enter the new PDF.
import { previewOffice, richWriter } from './rich-pages.js'
import { appendLetters } from './letter.js'
import { appendSourcePage } from './source-pages.js'
import { getDocument, GlobalWorkerOptions, PDFWorker, PasswordResponses, PermissionFlag } from 'pdfjs-dist/build/pdf.mjs'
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

const decodePicture=bytes=>bitmap(imageType(bytes))
async function drawSource(source, index, append) {
  if (source.office) {
    const {width,height}=source.office.pages[index-1]
    const ctx=surface(width*2,height*2)
    try{
      await previewOffice(source.office,index-1,ctx,decodePicture)
      await append(ctx.canvas)
    }finally{ctx.canvas.width=0}
    return
  }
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

function inCorrespondence(a, mail, artwork) {
  const letter = a.embedded === 'body' ? mail : a.embedded === 'thread' && mail.thread
  return a.type === 'image' && a.inline && a.cid && letter &&
    (letter.rich ? a.inLetter && letter.rich.cids.includes(a.cid.toLowerCase())
      : artwork[a.embedded].some(item => item.cid === a.cid))
}

// File titles identify sources, including unknown or disputed documents.
// A sorted list of unique page IDs alone cannot certify all parts survived
// inspection. Verify every source's real page count and inline placement.
function copySections(ids, lookup, mail, artwork) {
  check(mail.copyOnly === true && artwork && !mail.flags.length && ids.length === lookup.size, 'INCOMPLETE')
  const remaining = new Map(mail.attachments.map(a => [a.part, a]))
  const sections = []
  for (let pos = 0; pos < ids.length;) {
    const { source } = lookup.get(ids[pos])
    const doc = remaining.get(source.part)
    check(doc && source.sha === doc.sha, 'INCOMPLETE')
    remaining.delete(source.part)
    sections.push([doc.file, pos])
    const count = source.pdf?.numPages ?? source.office?.pages.length ?? 1
    for (let index = 1; index <= count; index++) {
      const next = lookup.get(ids[pos++])
      check(next?.source === source && next.index === index, 'INCOMPLETE')
    }
  }
  for (const a of remaining.values()) check(inCorrespondence(a, mail, artwork), 'INCOMPLETE')
  return sections
}

// A held packet can be read as one complete evidence copy. The planner
// identifies the invoice and estimate. Match its order against actual PDF
// page counts, rather than inferring a document boundary from extracted text.
function reviewStarts(ids, lookup, mail, artwork) {
  check(mail.reviewPacket === true && mail.thread && artwork && !mail.flags.length &&
    ids.length === lookup.size, 'INCOMPLETE')
  const docs = new Map()
  for (const a of mail.attachments) {
    if (a.type === 'pdf') {
      check(!docs.has(a.part) && !a.convertedPages, 'INCOMPLETE')
      docs.set(a.part, a)
    } else {
      // Reject unreferenced inline pictures even when normal filing would
      // skip a small logo. Each picture must be placed with its own letter.
      check(inCorrespondence(a, mail, artwork), 'INCOMPLETE')
    }
  }
  check(docs.size === 2 || docs.size === 3, 'INCOMPLETE')
  const starts = []
  for (let pos = 0; pos < ids.length;) {
    const { source } = lookup.get(ids[pos])
    const doc = docs.get(source.part)
    check(doc && source.pdf && source.sha === doc.sha && !!doc.nested === (starts.length === 2), 'INCOMPLETE')
    docs.delete(source.part)
    starts.push(pos)
    for (let page = 1; page <= source.pdf.numPages; page++) {
      const next = lookup.get(ids[pos++])
      check(next?.source === source && next.index === page, 'INCOMPLETE')
    }
  }
  check(!docs.size, 'INCOMPLETE')
  return starts
}

async function assemble(ids, lookup, mail, mode, label, artwork) {
  const globalCopy = mode === 'global-copy'
  const review = globalCopy || mode === 'review-copy'
  check(globalCopy === !!mail.copyOnly, 'INCOMPLETE')
  check(globalCopy ? label === 'COPY' : review ? label === 'INVOICE' : !mail.reviewPacket &&
    ['express', 'invoice', 'reviewed'].includes(mode), 'INCOMPLETE')
  check(Array.isArray(ids) && (globalCopy || ids.length) && new Set(ids).size === ids.length &&
    ids.every(id => lookup.has(id)), 'INCOMPLETE')
  // Each invoice has its own page group. Claims still require every page,
  // in original order for Express. The label comes from the screened planner.
  const splitInvoice = mode === 'invoice' || (mode === 'express' && label === 'INVOICE')
  const starts = globalCopy ? copySections(ids, lookup, mail, artwork)
    : review ? reviewStarts(ids, lookup, mail, artwork) : undefined
  if (mail.thread && !review) check(artwork && mode === 'express' && splitInvoice, 'INCOMPLETE')
  if (!splitInvoice) {
    check(ids.length === lookup.size, 'INCOMPLETE')
    if (mode === 'express') check(ids.every((id, i) => id === i + 1), 'INCOMPLETE')
  }
  // A photo package can only contain one complete invoice followed by every
  // photo in source order. Never emit a partial or interleaved evidence set.
  let photoStart
  if (splitInvoice && [...lookup.values()].some(p => p.source.image)) {
    const docs = [], photos = [], sources = new Set()
    for (const [id, { source }] of lookup) {
      if (source.image) photos.push(id)
      else { docs.push(id); sources.add(source) }
    }
    const sequence = docs.concat(photos)
    check(mode === 'express' && !mail.thread && sources.size === 1 && ids.length === sequence.length &&
      ids.every((id, i) => id === sequence[i]), 'INCOMPLETE')
    photoStart = docs.length
  }
  const pdf = await PDFDocument.create()
  pdf.setCreator('Auto Download')
  pdf.setTitle(review ? 'Review copy / Not for payment' : mode === 'express' ? 'EXPRESS MODE' : 'Auto Download')
  let total = 0
  async function append(canvas) {
    const { width, height } = canvas
    try {
      if (mail.thread) check(pdf.getPageCount() < MAX_PAGES)
      const blob = await bounded(new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.94)))
      check(blob?.size && (total += blob.size) <= MAX_BYTES)
      const image = await pdf.embedJpg(await blob.arrayBuffer())
      const scale = Math.min(612 / Math.min(width, height), 792 / Math.max(width, height))
      // Reserve a new strip below the source, even on a narrow receipt.
      const footer = review ? 24 : mode === 'express' ? 20 : 0
      const paper = review ? Math.max(globalCopy ? 340 : 280, width * scale) : width * scale
      const page = pdf.addPage([paper, height * scale + footer])
      page.drawImage(image, { width: width * scale, height: height * scale, x: (paper - width * scale) / 2, y: footer })
      if (mode === 'express') page.drawText('EXPRESS MODE', {
        x: 5, y: 7, size: Math.min(9, width * scale / 16), color: rgb(0.6, 0.2, 0.03)
      })
    } finally {
      canvas.width = 0
    }
  }
  const writer = await richWriter(pdf,decodePicture)
  for (const id of ids) {
    const { source, index, blank } = lookup.get(id)
    if (mail.thread && blank && !review) continue
    if (source.office) {
      await writer.append(source.office,index-1,mode==='express')
      if (globalCopy) {
        const page = pdf.getPage(pdf.getPageCount()-1)
        page.setSize(page.getWidth(), page.getHeight()+24)
        page.translateContent(0,24)
        page.resetPosition()
      }
      continue
    }
    // Render first even on a native-text path so a decode failure still
    // prevents filing. The original message stays off the network.
    await drawSource(source, index, async canvas => {
      if (!review && source.pdf && await appendSourcePage(pdf, source, index, mode === 'express')) return
      await append(canvas)
    })
  }
  check(globalCopy ? pdf.getPageCount() === ids.length : pdf.getPageCount() > 0, 'INCOMPLETE')
  await appendLetters(pdf, mail, mode, label, artwork, bitmap, photoStart, writer, starts)
  if (review) check(pdf.getPageCount() <= MAX_PAGES)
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

// Bound PDF work on both sides of the prompt, without counting the time
// someone spends finding the opening password against the rendering budget.
async function openPDF(task, ask, sha, name) {
  const challenge = new Promise(resolve => {
    task.onPassword = (reply, code) => resolve({ reply, code })
  })
  const opened = task.promise.then(pdf => ({ pdf }))
  const first = await bounded(Promise.race([opened, challenge]))
  let pdf = first.pdf
  if (!pdf) {
    check(first.code === PasswordResponses.NEED_PASSWORD && ask, 'password')
    const password = await ask({ sha, name })
    check(password, 'passwordSkipped')
    const refused = new Promise(resolve => {
      task.onPassword = () => resolve(null)
    })
    first.reply(password)
    pdf = await bounded(Promise.race([task.promise, refused]))
    if (!pdf) {
      await ask({ sha, name, wrong: true })
      throw error('passwordIncorrect')
    }
  }
  // A file can open without a prompt and still restrict export.
  const flags = await bounded(pdf.getPermissions())
  if (flags !== null || !first.pdf) {
    check(flags instanceof Set && [PermissionFlag.PRINT, PermissionFlag.COPY, PermissionFlag.ASSEMBLE]
      .every(flag => flags.has(flag)), 'restrictedPDF')
    check(ask, 'password')
    const [embedded, { info }] = await bounded(Promise.all([pdf.getAttachments(), pdf.getMetadata()]))
    check(!pdf.isPureXfa && !Object.keys(embedded || {}).length && !info.IsAcroFormPresent &&
      !info.IsXFAPresent && !info.IsCollectionPresent && !info.IsSignaturesPresent, 'interactivePDF')
  }
  return pdf
}

export async function inspect(attachments, express = false, recognize = null, thread = false, photoPacket = false, globalCopy = false, ask) {
  const pages = [], lookup = new Map(), tasks = []
  const artwork = globalCopy || thread || photoPacket ? { thread: [], body: [] } : undefined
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
    check(!closed && globalCopy === (mode === 'global-copy'), 'INCOMPLETE')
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
    for (const { bytes, type, part, file, sha, inline, embedded, cid, alt, office, inLetter } of attachments) {
      check(!seen.has(part) && Number.isInteger(part) && part > 0, 'INCOMPLETE')
      seen.add(part)
      check(bytes instanceof Uint8Array && bytes.length > 0, 'INCOMPLETE')
      check((inputSize += bytes.length) <= 32 * 1024 ** 2)
      const source = { part, sha }
      if (inLetter && inline && type==='image') continue
      if (office) {
        check(type==='pdf' && office.pages?.length && office.pages.length<=MAX_PAGES,'INCOMPLETE')
        source.office=office
      } else if (type === 'pdf') {
        failure = 'PDF'
        source.bytes = bytes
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
        source.pdf = await openPDF(task, globalCopy && ask, sha, file)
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
          group.push({ cid, alt, blob: source.image, number: group.length + 1 })
          continue
        }
        if (!globalCopy && inline && Math.max(width, height) <= 460 && Math.min(width, height) <= 145) continue
      }
      const count = source.office?.pages.length ?? source.pdf?.numPages ?? 1
      check(pages.length + count <= MAX_PAGES)
      for (let page = 1; page <= count; ++page) {
        let text = source.office?.pages[page-1].text ?? ''
        if (source.pdf && !express) {
          const original = await bounded(source.pdf.getPage(page))
          try { text = await extract(original) } finally { original.cleanup() }
        }
        const id = pages.length + 1
        const ocr = text.replace(/[^\p{L}\p{N}]/gu, '').length < 26 || (text.match(/\ufffd/g) || []).length > 8
        const record = { id, part, file, page, text, ocr, sha, image: !!source.image }
        if (source.office) {
          record.office = source.office.format
          record.ocr = false
        }
        if (!globalCopy && ((thread && page > 1) || photoPacket) && source.pdf && !express && !text) {
          await drawSource(source, page, canvas => {
            if (allWhite(canvas)) record.blank = true
          })
        }
        if (!source.office && !express && recognize && ocr) {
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
    if (['passwordIncorrect', 'passwordSkipped'].includes(e?.code)) throw error(e.code)
    throw e instanceof RenderError ? e : error(failure)
  }
}
