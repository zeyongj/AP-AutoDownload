// Run after npm ci. Exercise the actual offline worker and both models.
// No web server, user credentials, font installation or mail samples needed.
import test from 'node:test'
import assert from 'node:assert/strict'
import vm from 'node:vm'
import {buildOCR, ocrNotices} from './ocr-build.mjs'

function sample() {
  const width = 640, height = 240
  const rgba = new Uint8ClampedArray(width * height * 4).fill(255)
  // A synthetic row of large bitmap numerals.
  const glyphs = [
    [4, 12, 4, 4, 4, 4, 14],
    [14, 17, 1, 2, 4, 8, 31],
    [31, 2, 4, 2, 1, 17, 14],
    [2, 6, 10, 18, 31, 2, 2],
    [31, 16, 16, 30, 1, 17, 14],
    [14, 16, 16, 30, 17, 17, 14]
  ]
  for (const [i, rows] of glyphs.entries()) {
    for (const [y, line] of rows.entries()) {
      for (let x = 0; x < 5; ++x) {
        if (!(line & (16 >> x))) continue
        for (let j = 0; j < 13; ++j) {
          const start = ((y*12 + 74 + j) * width + i*81 + x*12 + 85)*4
          rgba.fill(0, start, start + 13*4)
        }
      }
    }
  }
  return {op:'page', width, height, rgba}
}

test('Local OCR recognizes a synthetic page and discards its contents before the next page', async () => {
  const {worker, models, wasm} = buildOCR()
  assert.deepEqual(Object.keys(models), ['eng','chi_sim'])
  assert.match(ocrNotices(), /Apache License/)
  let result
  const sandbox = {
    Blob, atob, Uint8Array, Uint8ClampedArray, TextDecoder, TextEncoder,
    DecompressionStream, Response, setTimeout, clearTimeout, performance,
    location:{href:'blob:offline'}, postMessage: message => {result = message}
  }
  sandbox.self = sandbox
  vm.runInNewContext(worker, sandbox, {codeGeneration:{strings:false, wasm:true}})
  await sandbox.onmessage({data:{op:'init', wasm, models}})
  assert(result.ok)
  const data = sample()
  await sandbox.onmessage({data})
  assert(result.ok)
  assert.match(result.text.replace(/\s/g,''), /123456/)
  assert(result.confidence > 0)
  data.rgba.fill(255)
  await sandbox.onmessage({data})
  assert(result.ok)
  assert.equal(result.text, '')
  assert.equal(result.confidence, 0)
  await sandbox.onmessage({data:{...data,width:10000,height:10000}})
  assert.equal(result.ok, false)
  assert.equal(Object.hasOwn(result,'text'), false)
})
