import { test } from 'node:test'
import assert from 'node:assert/strict'
import { PDFDocument } from 'pdf-lib'
import { getDocument } from 'pdfjs-dist/legacy/build/pdf.mjs'
import { appendLetters, displayLine } from './letter.js'

const letter = (subject,body)=>({headers:{Subject:subject,From:'office@example.invalid'},body})
async function read(t,mail,mode='express') {
  const pdf=await PDFDocument.create()
  pdf.addPage([612,792])
  await appendLetters(pdf,mail,mode,'INVOICE',{body:[],thread:[]})
  const task=getDocument({data:await pdf.save(),verbosity:0})
  t.after(()=>task.destroy())
  const doc=await task.promise
  const pages=[]
  for(let n=2;n<=doc.numPages;n++){
    const page=await doc.getPage(n)
    const text=await page.getTextContent()
    pages.push(text.items.map(x=>x.str).join(''))
    assert.deepEqual(await page.getAnnotations(),[])
  }
  const outline=await doc.getOutline()
  const sections=await Promise.all(outline.map(async s=>[s.title,await doc.getPageIndex(s.dest[0])]))
  return {pages,sections}
}

test('Correspondence is searchable and bookmark destinations follow the invoice',async t=>{
  const mail=letter('Final reply','A short conclusion.')
  mail.thread=letter('First request','Please see our estimate.')
  const {pages,sections}=await read(t,mail)
  assert.deepEqual(sections,[['Invoice',0],['Attached email thread',1],['Covering email',2]])
  assert.equal(pages.length,2)
  assert.match(pages[0],/First request.*Please see our estimate\./)
  assert.match(pages[1],/Final reply.*A short conclusion\./)
  for(const text of pages){
    assert.match(text,/EXPRESS MODE/)
    assert.doesNotMatch(text,/UNVERIFIED/)
  }
})

test('Wrap long messages and keep the next reply with its short body',async t=>{
  const body=Array.from({length:47},(_,i)=>'Line '+(i+1)).join('\n')
  const quoted='\n\nFrom: sender@example.invalid\nSent: Monday\nSubject: Work order\n\nSupporting detail.'
  const {pages}=await read(t,letter('Document',body+quoted),'invoice')
  assert.equal(pages.length,2)
  assert.match(pages[0],/Line 47/)
  assert.doesNotMatch(pages[0],/sender@example|EXPRESS MODE/)
  assert.match(pages[1],/sender@example.invalid.*Work order.*Supporting detail/)
  const many=await read(t,letter('A'.repeat(1600)+' End of subject','a'.repeat(4000)+' end of line.'))
  assert.match(many.pages.join(''),/End of subject/)
  assert.match(many.pages.join(''),/end of line\./)
})

test('Trim only presentation noise and keep the original charge and direct links',()=>{
  assert.equal(displayLine('  Amount payable $31.20  '),'Amount payable $31.20')
  assert.equal(displayLine('Local <local@example.invalid<mailto:local@example.invalid>>'),'Local <local@example.invalid>')
  assert.equal(displayLine('Office <mailto:ap@example.invalid>'),'Office <mailto:ap@example.invalid>')
  assert.equal(displayLine('<https://files.example.invalid/estimate.pdf>'),'<https://files.example.invalid/estimate.pdf>')
  assert.equal(displayLine('<https://mail.example.invalid/url?a=https%3A%2F%2Fassets.example.invalid%2Fa.png&c=tracking>'),'')
  assert.equal(displayLine('Portal <https://building.example.invalid>'),'Portal <https://building.example.invalid>')
  assert.equal(displayLine('https://files.example.invalid/attachment?id=108'),'https://files.example.invalid/attachment?id=108')
})

test('The photo bookmark points to the first photo and only the email gets a letter footer',async t=>{
  const pdf=await PDFDocument.create()
  for(let i=0;i<4;i++)pdf.addPage([612,792])
  await appendLetters(pdf,letter('Site visit','Complete.'),'express','INVOICE',null,null,2)
  const task=getDocument({data:await pdf.save(),verbosity:0})
  t.after(()=>task.destroy())
  const doc=await task.promise
  const outline=await doc.getOutline()
  assert.deepEqual(await Promise.all(outline.map(async s=>[s.title,await doc.getPageIndex(s.dest[0])])),
    [['Invoice',0],['Supporting photos',2],['Source email',4]])
  const text=async n=>(await (await doc.getPage(n)).getTextContent()).items.map(x=>x.str).join('')
  assert.equal(await text(3),'')
  assert.equal(await text(4),'')
  assert.match(await text(5),/Complete\..*5\s*\/\s*5/)
})
