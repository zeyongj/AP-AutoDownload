// The hosted and standalone builds use the exact same offline OCR worker.
// Keep the language files compressed until OCR is explicitly requested.
import {readFileSync} from 'node:fs'

const file = path => readFileSync(new URL(path, import.meta.url))
const core = 'node_modules/tesseract.js-core/'
const data = 'node_modules/@tesseract.js-data/'

export function buildOCR() {
  const models = {}
  for (const language of ['eng', 'chi_sim']) {
    models[language] = file(data + language + '/4.0.0_best_int/' + language + '.traineddata.gz').toString('base64')
  }
  return {
    client: file('ocr-client.js').toString(),
    worker: file(core + 'tesseract-core-lstm.js').toString() + '\n;\n' + file('ocr-worker.js').toString(),
    wasm: file(core + 'tesseract-core-lstm.wasm').toString('base64'),
    models
  }
}

export function ocrNotices() {
  return [
    'tesseract.js-core 6.1.2 · https://github.com/naptha/tesseract.js-core',
    'Tesseract English and Simplified Chinese language data · https://github.com/tesseract-ocr/tessdata',
    file(core + 'LICENSE').toString(),
    '@tesseract.js-data/eng and @tesseract.js-data/chi_sim 1.0.0 · https://github.com/naptha/tessdata',
    'MIT License · Copyright (c) Balearica and contributors',
    "Permission is hereby granted, free of charge, to any person obtaining a copy\nof this software and associated documentation files (the \"Software\"), to deal\nin the Software without restriction, including without limitation the rights\nto use, copy, modify, merge, publish, distribute, sublicense, and/or sell\ncopies of the Software, and to permit persons to whom the Software is\nfurnished to do so, subject to the following conditions:\n\nThe above copyright notice and this permission notice shall be included in all\ncopies or substantial portions of the Software.\n\nTHE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR\nIMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,\nFITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE\nAUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER\nLIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,\nOUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE\nSOFTWARE."
  ].join('\n\n')
}
