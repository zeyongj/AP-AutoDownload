// Run after npm ci. Use generated invoices only, including page offsets,
// mixed orientations, split packages and documents requiring raster fallback.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { fileURLToPath } from 'node:url'
import { PDFDocument, PDFName, degrees, rgb } from 'pdf-lib'
import { getDocument } from 'pdfjs-dist/legacy/build/pdf.mjs'
import { appendSourcePage, protectedPagesComplete } from './source-pages.js'

async function renderable(t, doc) {
  const bytes = await doc.save()
  const loading = getDocument({
    data: bytes.slice(), verbosity: 0,
    standardFontDataUrl: fileURLToPath(new URL('./node_modules/pdfjs-dist/standard_fonts/', import.meta.url))
  })
  t.after(() => loading.destroy())
  return { bytes, pdf: await loading.promise }
}

async function pixels(doc, index) {
  const page = await doc.getPage(index)
  const viewport = page.getViewport({ scale: 1 })
  const surface = doc.canvasFactory.create(viewport.width, viewport.height)
  try {
    await page.render({ viewport, canvas: surface.canvas }).promise
    return surface.context.getImageData(0, 0, viewport.width, viewport.height).data
  } finally {
    doc.canvasFactory.destroy(surface)
  }
}

async function text(doc, index) {
  const page = await doc.getPage(index)
  return (await page.getTextContent()).items.map(item => item.str).join(' ')
}

test('Invoice text remains selectable and source pixels match across rotations and offsets', async t => {
  const doc = await PDFDocument.create(), output = await PDFDocument.create()
  for (const rotation of [0, 90, 180, 270]) {
    const p = doc.addPage([300, 250])
    p.setMediaBox(8, 17, 300, 250)
    p.setRotation(degrees(rotation))
    p.drawText('Invoice #123', { x: 25, y: 110, size: 16 })
    p.drawRectangle({ x: 32, y: 25, width: 55, height: 30, color: rgb(0, 0.5, 1) })
  }
  const source = await renderable(t, doc)
  for (let i = 1; i <= 4; ++i) assert.ok(await appendSourcePage(output, source, i, true))
  const { pdf } = await renderable(t, output)
  for (let i = 1; i <= 4; ++i) {
    const content = await text(pdf, i)
    assert.match(content, /Invoice #123/)
    assert.match(content, /EXPRESS MODE/)
    const original = await pixels(source.pdf, i), copy = await pixels(pdf, i)
    assert.equal(copy.length, original.length + 4 * 20 * (i % 2 ? 300 : 250))
    assert.ok(original.every((v, n) => v === copy[n]))
    assert.ok(copy.subarray(original.length).some(v => v !== 255))
  }
})

test('Only selected static evidence enters the package, in requested order', async t => {
  const doc = await PDFDocument.create(), output = await PDFDocument.create()
  for (const ref of ['First', 'Separate', 'Last']) {
    doc.addPage().drawText(ref + ' invoice', { x: 30, y: 300 })
  }
  // The bundled synthetic examples use named Type 1 font dictionaries.
  await doc.flush()
  const fonts = doc.getPage(0).node.Resources().lookup(PDFName.of('Font'))
  fonts.lookup(fonts.keys()[0]).set(PDFName.of('Name'), PDFName.of('F1'))
  doc.setTitle('Original metadata')
  const source = await renderable(t, doc)
  for (const n of [3, 1]) assert.ok(await appendSourcePage(output, source, n))
  const { pdf } = await renderable(t, output)
  assert.equal(pdf.numPages, 2)
  assert.equal(await text(pdf, 1), 'Last invoice')
  assert.equal(await text(pdf, 2), 'First invoice')
  assert.notEqual((await pdf.getMetadata()).info.Title, 'Original metadata')
})

test('Forms, annotations, actions, hidden resources and cropped content require rendered pixels', async t => {
  const key = PDFName.of
  const cases = [
    (doc, p) => p.node.set(key('Annots'), doc.context.obj([{ Subtype: 'Widget' }])),
    doc => doc.catalog.set(key('AcroForm'), doc.context.obj({})),
    doc => doc.catalog.set(key('Names'), doc.context.obj({ EmbeddedFiles: {} })),
    doc => doc.catalog.set(key('OpenAction'), doc.context.obj({ S: 'GoTo' })),
    (doc, p) => p.node.set(key('AA'), doc.context.obj({})),
    (doc, p) => p.setCropBox(0, 0, 300, 400),
    (doc, p) => p.node.Resources().set(key('XObject'), doc.context.obj({ Other: {
      Type: 'XObject', Subtype: 'Form' } })),
    (doc, p) => p.node.Resources().set(key('ExtGState'), doc.context.obj({ Other: {
      Type: 'ExtGState', Metadata: doc.context.register(doc.context.stream('private notes')) } })),
    (doc, p) => p.node.Resources().set(key('Font'), doc.context.obj({ Other: {
      Type: 'Font', FontDescriptor: { Type: 'FontDescriptor', FontFile2:
        doc.context.register(doc.context.stream('data', { F: 'ExternalSource' })) } } })),
    (doc, p) => p.node.Resources().set(key('Font'), doc.context.obj({ Other: {
      Type: 'Font', FontDescriptor: doc.addPage().ref } }))
  ]
  for (const configure of cases) {
    const input = await PDFDocument.create(), output = await PDFDocument.create()
    const p = input.addPage()
    p.drawText('Static invoice', { y: 400 })
    configure(input, p)
    const source = await renderable(t, input)
    assert.equal(await appendSourcePage(output, source, 1, true), false, String(configure))
    assert.equal(output.getPageCount(), 0)
    assert.equal(output.context.enumerateIndirectObjects().length, 3)
  }
})

test('Page identity mismatch, parse failure or oversize input leaves no partial page', async t => {
  const input = await PDFDocument.create(), output = await PDFDocument.create()
  input.addPage().drawText('Fictional document')
  const source = await renderable(t, input)
  const other = { numPages: 1, getPage: async () => ({ ref: { num: -1 } }) }
  for (const candidate of [
    { ...source, pdf: other }, { ...source, bytes: Uint8Array.of(1, 2, 3) },
    { ...source, bytes: new Uint8Array(8 * 1024 * 1024 + 1) }
  ]) {
    assert.equal(await appendSourcePage(output, candidate, 1), false)
    assert.equal(output.getPageCount(), 0)
  }
})

test('protected copy preflight rejects embedded evidence, including a PDF.js attachment Map', async t => {
  const doc = await PDFDocument.create()
  doc.addPage([310, 220])
  const simple = await renderable(t, doc)
  assert.equal(await protectedPagesComplete(simple.pdf), true)
  await doc.attach(new Uint8Array([1, 2, 3]), 'support.txt')
  const packet = await renderable(t, doc)
  assert.equal((await packet.pdf.getAttachments()).size, 1)
  assert.equal(await protectedPagesComplete(packet.pdf), false)
  const form = await PDFDocument.create()
  form.getForm().createTextField('amount').addToPage(form.addPage())
  assert.equal(await protectedPagesComplete((await renderable(t, form)).pdf), false)
})
