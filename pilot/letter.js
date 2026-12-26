// Letter-size, selectable correspondence. The display pass is separate from
// the original body used for duplicate checks, bank screening and review.
import { PDFHexString, PDFName, rgb } from 'pdf-lib'
import { letterFont } from './letter-font.js'

const color = n => rgb((n>>16)/255, ((n>>8)&255)/255, (n&255)/255)
const ink=color(0x152d43),muted=color(0x435e70),teal=color(0x076a6f)
const border=color(0xccd9de),heading=color(0x103549),copper=color(0x964709)
const left=46, right=566, bottom=743
const head=/^(From|To|Cc|Sent|Date|Subject|发件人|收件人|抄送|发送时间|日期|主题)\s*[:：]\s*(.*)$/i
const shortLabel={from:'FROM',to:'TO',cc:'CC',sent:'SENT',date:'DATE',subject:'SUBJECT'}

// Preserve a standalone URL and its host. Suppress redundant Outlook link
// targets and image trackers in signatures, without resolving any link.
export function displayLine(s) {
  s=s.trim()
  if (/^[-_]{4,}$/.test(s)) return ''
  if (/^\[(?:Icon|Photo|App Banner Image|__tpx__)\](?:<https?:\/\/[^<>]*>)?$/i.test(s)) return ''
  return s.replace(/<(mailto:|tel:|https?:\/\/)([^<>]*)>/gi,(full,kind,target,pos)=>{
    const before=s.slice(Math.max(0,pos-400),pos).trim().toLowerCase()
    if (/^mailto:/i.test(kind)) return !target || before.endsWith(target.toLowerCase())?'':full
    if (/^tel:/i.test(kind)) return !target || before.replace(/\D/g,'').endsWith(target.replace(/\D/g,''))?'':full
    let u
    try { u=new URL(kind+target) } catch {return full}
    if (/^\/[^ ]*\.(png|gif|jpe?g|webp|svg)$/i.test(u.pathname) && !before) return ''
    if (before.endsWith(u.hostname.toLowerCase()) && u.pathname==='/') return ''
    // An Outlook Safe Links URL may encode the real link. Show its destination
    // in plain text instead of the surrounding tracking query.
    const dest=u.searchParams.get('url') || u.searchParams.get('u') ||
      (u.pathname==='/url' && u.searchParams.get('a'))
    if (dest && /^https?:\/\//i.test(dest)) {
      try {
        const original=new URL(dest)
        if (/^\/.*\.(png|gif|jpe?g|webp|svg)$/i.test(original.pathname) && !before) return ''
        if (before.endsWith(original.hostname.toLowerCase()) && original.pathname==='/') return ''
        return '<'+original.origin+original.pathname+'>'
      } catch {return full}
    }
    return full
  }).trim()
}

function wrap(text,width,size,bold,max) {
  const lines=[]
  let line='',used=0
  const space=width(' ',size,bold)
  for (const word of text.split(/\s+/u)) {
    if (!word) continue
    const w=width(word,size,bold)
    if (line && used+space+w<=max) {line+=' '+word;used+=space+w;continue}
    if (line) lines.push(line)
    if (w<=max) {line=word;used=w;continue}
    line='';used=0
    for (const ch of word) {
      const cw=width(ch,size,bold)
      if (line && used+cw>max) {lines.push(line);line='';used=0}
      line+=ch;used+=cw
    }
  }
  if (line) lines.push(line)
  return lines
}

function sections(letter,art,font) {
  const {headers,body}=letter,blocks=[]
  const unused=new Set(art)
  let block,quoted=false
  function space(h) {
    if (block.length && !block.at(-1).space) block.push({h,space:true})
  }
  function start() {
    if (block) space(6)
    block=[]
    if (blocks.length) {block.push({rule:true,h:10});quoted=true}
    blocks.push(block)
  }
  function field(key,value,base=false) {
    const label=shortLabel[key.toLowerCase()]||key
    const size=base?9.55:9.15, bold=label==='SUBJECT'||label==='主题'
    const lines=wrap(value,font.width,size,bold,right-114)
    lines.forEach((text,i)=>block.push({label:i?'':label,text,x:114,size,bold,
      color:base?ink:muted,h:base?12.8:11.4,header:true}))
  }
  function picture(item) {
    block.push({item,h:item.height+6})
    unused.delete(item)
  }
  start()
  for (const key of ['From','To','Cc','Date']) if (headers[key]) field(key,headers[key],true)
  space(4)
  for (let line of (body || '[No message body]').split(/\r\n?|\n|\u2028|\u2029/)) {
    line=line.trim()
    if (!line) {space(2.1);continue}
    if (/^(?:From|发件人)\s*[:：]/i.test(line)) start()
    const ref=/^\[cid:([^\]]+)\]$/i.exec(line)
    const item=ref?art.find(a=>a.cid===ref[1]):art.find(a=>a.alt && line==='['+a.alt+']')
    if (item) {picture(item);continue}
    line=displayLine(line)
    if (!line) continue
    const pair=quoted && head.exec(line)
    if (pair) {field(pair[1],pair[2]);continue}
    if (quoted) {space(5);quoted=false}
    for (const text of wrap(line,font.width,10,false,right-left))
      block.push({text,x:left,size:10,color:ink,h:12.35})
  }
  for (const item of unused) picture(item)
  return blocks
}

function paginate(blocks,top) {
  let page=[]
  const pages=[page]
  function next() {
    if (pages.length>=80) throw Error('Too many email pages')
    page=[];pages.push(page);top=86
  }
  for (const block of blocks) {
    const total=block.reduce((h,r)=>h+r.h,0)
    let prefix=0
    for (const r of block) {
      prefix+=r.h
      if (!(r.header||r.rule||r.space)) break
    }
    // Keep each short reply together, or keep at least its header and opening.
    if (page.length && top+(total<=bottom-86?total:prefix)>bottom) next()
    for (const row of block) {
      if (row.space && (!page.length || top+row.h>bottom)) continue
      if (top+row.h>bottom) next()
      if (!page.length && row.rule) continue
      page.push({...row,top})
      top+=row.h
    }
  }
  return pages
}

async function embedArt(pdf,items,bitmap) {
  const result=[]
  for (const item of items || []) {
    const b=await bitmap(item.blob)
    try {
      const canvas=document.createElement('canvas')
      canvas.width=b.width;canvas.height=b.height
      const ctx=canvas.getContext('2d')
      ctx.fillStyle='white';ctx.fillRect(0,0,b.width,b.height)
      ctx.drawImage(b,0,0)
      const bytes=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',0.96))
      canvas.width=0
      const image=await pdf.embedJpg(await bytes.arrayBuffer())
      const sc=Math.min(0.55,410/b.width,51/b.height)
      result.push({cid:item.cid,alt:item.alt,image,width:b.width*sc,height:b.height*sc})
    } finally {b.close()}
  }
  return result
}

function bookmarks(pdf,sections) {
  const ctx=pdf.context, root=ctx.nextRef(),refs=sections.map(()=>ctx.nextRef())
  sections.forEach(([title,index],i)=>{
    const entry={Title:PDFHexString.fromText(title),Parent:root,Dest:[pdf.getPage(index).ref,'Fit']}
    if (i>0) entry.Prev=refs[i-1]
    if (i+1<refs.length) entry.Next=refs[i+1]
    ctx.assign(refs[i],ctx.obj(entry))
  })
  ctx.assign(root,ctx.obj({Type:'Outlines',First:refs[0],Last:refs.at(-1),Count:refs.length}))
  pdf.catalog.set(PDFName.of('Outlines'),root)
}

export async function appendLetters(pdf,mail,mode,label,artwork,bitmap,photoStart,writer,reviewStarts) {
  const font=writer?.font||await letterFont(pdf),express=mode==='express'
  const docs=[]
  if (mail.thread) docs.push(['Attached email thread',mail.thread,artwork.thread])
  docs.push([mail.thread?'Covering email':'Source email',mail,artwork?.body])
  const globalCopy=mode==='global-copy'
  const review=globalCopy || mode==='review-copy'
  const entries=globalCopy ? [...reviewStarts] : review ? reviewStarts.map((start,i)=>[
    ['Invoice','Estimate','Attachment from email thread'][i],start
  ]) : [[label==='INVOICE'?'Invoice':'Source documents',0]]
  const emailStart=pdf.getPageCount()
  if (photoStart) entries.push(['Supporting photos',photoStart])
  for (const [title,letter,art] of docs) {
    entries.push([title,pdf.getPageCount()])
    if (letter.rich && writer) {
      for(let i=0;i<letter.rich.pages.length;i++) await writer.append(letter.rich,i,express,title)
      continue
    }
    const items=await embedArt(pdf,art,bitmap)
    const subject=(letter.headers.Subject||'(No subject)').trim()||'(No subject)'
    const lines=wrap(subject,font.width,17,true,right-left)
    const blocks=sections(letter,items,font)
    const big=lines.length<=4
    if (!big) blocks.unshift(lines.map(text=>({text,x:left,size:17,bold:true,color:heading,h:21})))
    const pages=paginate(blocks,big?110+(lines.length-1)*21:76)
    for (const [i,rows] of pages.entries()) {
      const page=pdf.addPage([612,792])
      const text=(s,x,top,size,col,bold=false,end=false)=>font.draw(page,s,
        end?x-font.width(s,size,bold):x,792-top,size,col,bold)
      const rule=(top,color=border)=>page.drawLine({start:{x:left,y:792-top},end:{x:right,y:792-top},thickness:0.65,color})
      text(title.toUpperCase(),left,38,9.6,teal,true)
      if (express) text('EXPRESS MODE',right,38,8.5,copper,true,true)
      rule(50,teal)
      if (!i && big) {
        lines.forEach((s,j)=>text(s,left,83+j*21,17,heading,true))
        rule(96+(lines.length-1)*21)
      } else if (i) {
        text(wrap(subject.slice(0,240),font.width,10,true,right-left)[0]||title,left,70,10,ink,true)
      }
      for (const r of rows) {
        if (r.rule) rule(r.top+1)
        if (r.label) text(r.label,left,r.top+r.size,7.85,teal,true)
        if (r.text) text(r.text,r.x,r.top+r.size,r.size,r.color,r.bold)
        if (r.item) page.drawImage(r.item.image,{x:left,y:792-r.top-r.item.height-2,width:r.item.width,height:r.item.height})
      }
      rule(750)
      text('Auto Download     /     '+title,left,768,8.7,muted)
    }
  }
  const count=pdf.getPageCount()
  // The renderer reserved 24 points below every source page for this
  // warning. Letters have a free right header, including rich HTML pages.
  for (let i=review?0:emailStart;i<count;i++) {
    const page=pdf.getPage(i),source=i<emailStart
    if (review) {
      const stamp=(globalCopy?'EXPRESS MODE / ':'')+'REVIEW COPY / NOT FOR PAYMENT'
      const x=source?16:page.getWidth()-42-font.width(stamp,9,true)
      font.draw(page,stamp,x,source?8:page.getHeight()-35,9,copper,true)
    }
    const s=(i+1)+'   /   '+count
    font.draw(page,s,(source?page.getWidth()-16:right)-font.width(s,9,true),source?8:24,9,muted,true)
  }
  font.finish()
  bookmarks(pdf,entries)
}
