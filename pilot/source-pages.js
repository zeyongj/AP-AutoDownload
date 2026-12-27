// The caller has already rendered the page successfully with PDF.js. Keep
// the text/vector stream only for simple, static pages. Otherwise the caller
// uses the checked pixels. Never import a source page dictionary or page tree.
import {
  PDFArray, PDFBool, PDFDict, PDFDocument, PDFHexString, PDFName, PDFNull,
  PDFNumber, PDFObjectCopier, PDFRawStream, PDFString, concatTransformationMatrix,
  drawObject, popGraphicsState, pushGraphicsState, rgb
} from 'pdf-lib'

const name = PDFName.of
const documents = new WeakMap()
const outputBytes = new WeakMap()
const MiB = 1024 * 1024

function requireStatic(ok) {
  if (!ok) throw Error('Use rendered page')
}

function filters(obj) {
  if (!obj) return undefined
  if (obj instanceof PDFArray) {
    requireStatic(obj.size() === 2 && obj.lookup(0) === name('ASCII85Decode') &&
      obj.lookup(1) === name('FlateDecode'))
    return ['ASCII85Decode', 'FlateDecode']
  }
  requireStatic(obj === name('FlateDecode') || obj === name('ASCII85Decode'))
  return obj.decodeText()
}

// Only permit passive font, colour and basic drawing-state dictionaries.
// In particular no external stream (/F), action, page reference, annotation,
// attachment, alternate image, Type 3 program or shared Form XObject may pass.
const resourceKeys = new Set(`
  Type Subtype Name Length Length1 Length2 Length3 Filter
  BaseFont FontDescriptor Encoding ToUnicode FirstChar LastChar Widths DescendantFonts
  BaseEncoding Differences CIDSystemInfo Registry Ordering Supplement CIDToGIDMap DW W DW2 W2
  FontName FontFamily FontStretch FontWeight Flags FontBBox ItalicAngle Ascent Descent
  Leading CapHeight XHeight StemV StemH AvgWidth MaxWidth MissingWidth FontFile FontFile2
  FontFile3 CharSet Style Panose CIDSet
  N Alternate Range WhitePoint BlackPoint Gamma Matrix
  LW LC LJ ML D RI OP op OPM FL SM SA BM CA ca AIS TK
`.trim().split(/\s+/))
const types = new Set(['Font', 'FontDescriptor', 'Encoding', 'ExtGState', 'CMap'])
const subtypes = new Set(['Type1', 'TrueType', 'Type0', 'CIDFontType0', 'CIDFontType2',
  'OpenType', 'Type1C', 'CIDFontType0C'])
const streamKeys = new Set(['ToUnicode', 'FontFile', 'FontFile2', 'FontFile3', 'CIDSet', 'CIDToGIDMap', 'ICCBased'])

function checkResources(resources) {
  let count = 0, size = 0
  const seen = new Set()
  function visit(obj, field, depth) {
    requireStatic(++count <= 50000 && depth <= 18)
    if (obj instanceof PDFName || obj === PDFNull || obj instanceof PDFBool) return
    if (obj instanceof PDFNumber) return requireStatic(Number.isFinite(obj.asNumber()))
    if (obj instanceof PDFString || obj instanceof PDFHexString) {
      return requireStatic(obj.sizeInBytes() <= 1024 && !/[()]/.test(obj.asString()))
    }
    if (obj instanceof PDFRawStream) {
      requireStatic(streamKeys.has(field))
      if (seen.has(obj)) return
      size += obj.getContentsSize()
      requireStatic(size <= 8 * MiB)
      visit(obj.dict, field, depth + 1)
    } else if (obj instanceof PDFArray) {
      const icc = obj.lookup(0) === name('ICCBased')
      for (let i = 0; i < obj.size(); ++i) {
        visit(obj.lookup(i), icc && i === 1 ? 'ICCBased' : '', depth + 1)
      }
    } else {
      requireStatic(obj instanceof PDFDict)
      for (const k of obj.keys()) {
        const key = k.decodeText(), child = obj.lookup(k)
        requireStatic(resourceKeys.has(key))
        if (key === 'Type') requireStatic(child instanceof PDFName && types.has(child.decodeText()))
        if (key === 'Subtype') requireStatic(child instanceof PDFName && subtypes.has(child.decodeText()))
        if (key === 'Name') requireStatic(child instanceof PDFName)
        if (key === 'Filter') filters(child)
        visit(child, key, depth + 1)
      }
    }
    seen.add(obj)
  }
  for (const key of resources.keys()) {
    const group = resources.lookup(key)
    if (key === name('ProcSet')) {
      requireStatic(group instanceof PDFArray && group.size() <= 16)
      for (let i = 0; i < group.size(); ++i) requireStatic(group.lookup(i) instanceof PDFName)
      continue
    }
    requireStatic(group instanceof PDFDict)
    if (!group.keys().length) continue
    requireStatic(['Font', 'ColorSpace', 'ExtGState'].includes(key.decodeText()))
    for (const k of group.keys()) visit(group.lookup(k), '', 0)
  }
  return size
}

async function load(source) {
  requireStatic(source.bytes instanceof Uint8Array && source.bytes.length <= 8 * MiB)
  const doc = await PDFDocument.load(source.bytes, { updateMetadata: false, throwOnInvalidObject: true })
  for (const key of ['AcroForm', 'Names', 'OpenAction', 'AA', 'AF', 'OCProperties', 'Perms', 'Collection']) {
    requireStatic(!doc.catalog.has(name(key)))
  }
  requireStatic(doc.getPageCount() === source.pdf.numPages && doc.getPageCount() <= 80)
  return doc
}

// Map the source coordinates onto an upright page at 1:1 scale. Rotate the
// evidence alone so the extra footer is always below the visible invoice.
function geometry(page, rendered, footer) {
  const { x, y, width: w, height: h } = page.getMediaBox()
  const rotation = ((page.getRotation().angle % 360) + 360) % 360
  requireStatic(page.ref.objectNumber === rendered.ref.num &&
    page.ref.generationNumber === rendered.ref.gen && rotation === rendered.rotate &&
    rendered.userUnit === 1 && w >= 72 && h >= 72 && w <= 4000 && h <= 4000)
  const box = [x, y, x + w, y + h]
  requireStatic(box.every((v, i) => Math.abs(v) <= 10000 && Math.abs(v - rendered.view[i]) < 0.001))
  const matrix = {
    0: [1, 0, 0, 1, -x, footer - y],
    90: [0, -1, 1, 0, -y, footer + x + w],
    180: [-1, 0, 0, -1, x + w, footer + y + h],
    270: [0, 1, -1, 0, y + h, footer - x]
  }[rotation]
  requireStatic(matrix)
  return { box, matrix, dimensions: rotation % 180 ? [h, w + footer] : [w, h + footer] }
}

export async function appendSourcePage(pdf, source, index, express = false) {
  let added = false
  try {
    if (!documents.has(source)) documents.set(source, load(source))
    const doc = await documents.get(source)
    const page = doc.getPage(index - 1), node = page.node
    for (const key of ['AA', 'AF', 'Group', 'UserUnit', 'PresSteps', 'Dur', 'VP']) {
      requireStatic(!node.has(name(key)))
    }
    requireStatic(!node.Annots()?.size())
    const { box, matrix, dimensions } = geometry(page, await source.pdf.getPage(index), express ? 20 : 0)
    let stream = node.Contents()
    if (stream instanceof PDFArray && stream.size() === 1) stream = stream.lookup(0)
    requireStatic(stream instanceof PDFRawStream && stream.getContentsSize() > 0)
    requireStatic(stream.dict.keys().every(k => k === name('Length') || k === name('Filter')))
    const filter = filters(stream.dict.lookup(name('Filter')))
    const resources = node.Resources()
    const bytes = (outputBytes.get(pdf) || 0) + stream.getContentsSize() + checkResources(resources)
    requireStatic(bytes <= 24 * MiB)

    // Reuse the already checked, encoded page operators without inflating them.
    // No source metadata, bookmarks, shared image resources or other pages.
    const context = pdf.context
    const ref = context.register(context.stream(stream.getContents(), {
      Type: 'XObject', Subtype: 'Form', FormType: 1, BBox: box, Filter: filter,
      Resources: PDFObjectCopier.for(doc.context, context).copy(resources)
    }))
    const dest = pdf.addPage(dimensions)
    added = true
    const key = dest.node.newXObject('Invoice', ref)
    dest.pushOperators(pushGraphicsState(), concatTransformationMatrix(...matrix),
      drawObject(key), popGraphicsState())
    if (express) dest.drawText('EXPRESS MODE', {
      x: 6, y: 7, size: Math.min(9, dimensions[0] / 12), color: rgb(150 / 255, 71 / 255, 9 / 255)
    })
    outputBytes.set(pdf, bytes)
    return true
  } catch {
    if (added) pdf.removePage(pdf.getPageCount() - 1)
    return false
  }
}

// Protected files are flattened. Reject evidence that cannot survive that
// operation. PDF.js returns a Map for the embedded-file catalogue, or null.
export async function protectedPagesComplete(pdf) {
  const [embedded, { info }] = await Promise.all([pdf.getAttachments(), pdf.getMetadata()])
  if (embedded !== null || pdf.isPureXfa || info.IsAcroFormPresent ||
      info.IsXFAPresent || info.IsCollectionPresent || info.IsSignaturesPresent) return false
  for (let n = 1; n <= pdf.numPages; n++) {
    const page = await pdf.getPage(n)
    if ((await page.getAnnotations()).some(a => a.subtype === 'FileAttachment' || a.file)) return false
  }
  return true
}
