// The only inputs are bounded geometry, text, RGB colors and locally decoded
// raster images. Neither HTML nor XML is ever inserted into the page DOM.
import { rgb } from 'pdf-lib'
import { letterFont } from './letter-font.js'

function color(hex) {
  const n=parseInt(hex.slice(1),16)
  return rgb((n>>16)/255,((n>>8)&255)/255,(n&255)/255)
}
const rule='#BFCDD9', accent='#12655E', muted='#495C70', expressInk='#92430E'
function art(doc,index) {
  const encoded=doc.images[index]
  if (typeof encoded!=='string') throw Error('Missing picture')
  return Uint8Array.from(atob(encoded),c=>c.charCodeAt(0))
}

function commands(doc,index,title,express) {
  const {width:w,height:h,ops}=doc.pages[index]
  const text=(x,y,s,size,ink)=>['text',x,y,w-x-30,s,size,ink,1]
  return [
    text(38,34,title.toUpperCase(),10,accent),
    ...(express?[text(w-151,34,'EXPRESS MODE',9,expressInk)]:[]),
    ['box',38,43,w-76,.8,rule,false],
    ...ops,
    ['box',38,h-38,w-76,.7,rule,false],
    text(38,h-22,'Auto Download',8,muted),
    ...(doc.format?[text(w-94,h-22,(index+1)+' / '+doc.pages.length,8,muted)]:[])
  ]
}
const officeTitle=doc=>['xls','xlsx'].includes(doc.format)?'Excel attachment':'Word attachment'

export async function previewOffice(doc,index,ctx,decode) {
  const {width,height}=doc.pages[index]
  ctx.scale(ctx.canvas.width/width,ctx.canvas.height/height)
  ctx.fillStyle='#fff'
  ctx.fillRect(0,0,width,height)
  let nextX=0
  for(const [kind,x,y,a,b,c,d,flags] of commands(doc,index,officeTitle(doc),false)){
    if(kind==='text'){
      ctx.fillStyle=d
      ctx.font=(flags&2?'italic ':'')+(flags&1?'bold ':'')+c+'px Arial,sans-serif'
      const start=flags&8?nextX:x, w=Math.min(a,ctx.measureText(b).width)
      ctx.fillText(b,start,y,a)
      if(flags&4)ctx.fillRect(start,y+1,w,.55)
      nextX=start+w
    } else if(kind==='box'){
      if(c){ctx.fillStyle=c;ctx.fillRect(x,y,a,b)}
      if(d){ctx.lineWidth=.55;ctx.strokeStyle=rule;ctx.strokeRect(x,y,a,b)}
    } else if(kind==='image'){
      const im=await decode(art(doc,c))
      try{ctx.drawImage(im,x,y,a,b)}finally{im.close()}
    } else throw Error('Invalid operation')
  }
}

export async function richWriter(pdf,decode) {
  const font=await letterFont(pdf)
  const cache=new WeakMap()
  async function image(doc,index) {
    if(!cache.has(doc))cache.set(doc,new Map())
    const lookup=cache.get(doc)
    if(!lookup.has(index)){
      const im=await decode(art(doc,index))
      const surface=document.createElement('canvas')
      try {
        const scale=Math.min(1,2000/Math.max(im.width,im.height))
        surface.width=Math.max(1,Math.round(im.width*scale))
        surface.height=Math.max(1,Math.round(im.height*scale))
        const ctx=surface.getContext('2d',{alpha:false})
        ctx.fillStyle='#fff'
        ctx.fillRect(0,0,surface.width,surface.height)
        ctx.drawImage(im,0,0,surface.width,surface.height)
        const blob=await new Promise(r=>surface.toBlob(r,'image/jpeg',.96))
        if(!blob?.size)throw Error('Invalid picture')
        lookup.set(index,await pdf.embedJpg(await blob.arrayBuffer()))
      }finally{im.close();surface.width=0}
    }
    return lookup.get(index)
  }
  async function append(doc,index,express,title=officeTitle(doc)){
    const {width,height}=doc.pages[index]
    const page=pdf.addPage([width,height])
    let nextX=0
    for(const [kind,x,top,a,b,c,d,flags] of commands(doc,index,title,express)){
      const y=height-top
      if(kind==='text'){
        const bold=!!(flags&1),ink=color(d)
        const w=font.width(b,c,bold),scale=Math.min(1,a/(w||1))
        const start=flags&8?nextX:x
        font.draw(page,b,start,y,c,ink,bold,scale,!!(flags&2))
        nextX=start+w*scale
        if(flags&4)page.drawRectangle({x:start,y:y-1.5,width:w*scale,height:.55,color:ink})
      } else if(kind==='box'){
        if(c||d)page.drawRectangle({x,y:y-b,width:a,height:b,
          ...(c?{color:color(c)}:{}),...(d?{borderWidth:.55,borderColor:color(rule)}:{})})
      } else if(kind==='image'){
        page.drawImage(await image(doc,c),{x,y:y-b,width:a,height:b})
      } else throw Error('Invalid operation')
    }
  }
  return {append,font}
}
