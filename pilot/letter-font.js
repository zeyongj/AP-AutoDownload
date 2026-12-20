// Native PDF text for the common case. For other characters, make a small
// per-document Type 3 font from the browser's own glyphs. Its ToUnicode map
// makes CJK text searchable without downloading fonts or sending any text.
import { StandardFonts, PDFHexString, PDFName, beginText, endText, setFillingColor,
  setFontAndSize, setTextMatrix, showText } from 'pdf-lib'

const hex = n => n.toString(16).padStart(2, '0')
const units = s => PDFHexString.fromText(s).asString().slice(4)

function unicodeMap(chars) {
  const lines = [
    '/CIDInit /ProcSet findresource begin', '12 dict begin', 'begincmap',
    '/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def',
    '/CMapName /AutoDownload-UCS def', '/CMapType 2 def',
    '1 begincodespacerange', '<00> <FF>', 'endcodespacerange'
  ]
  for (let start = 0; start < chars.length; start += 100) {
    const batch = chars.slice(start,start+100)
    lines.push(batch.length+' beginbfchar')
    batch.forEach((char,i) => lines.push('<'+hex(start+i+1)+'> <'+units(char)+'>'))
    lines.push('endbfchar')
  }
  return lines.concat('endcmap','CMapName currentdict /CMap defineresource pop','end','end','').join('\n')
}

export async function letterFont(pdf) {
  const fonts = await Promise.all([StandardFonts.Helvetica,StandardFonts.HelveticaBold].map(f=>pdf.embedFont(f)))
  const allowed = new Set(fonts[0].getCharacterSet())
  const ctx = pdf.context, cache = [new Map(),new Map()], groups = []
  let pen, count = 0
  function localGlyph(char, bold) {
    if (++count > 4096) throw Error('Character budget exceeded')
    if (!pen) {
      const canvas = document.createElement('canvas')
      canvas.width = canvas.height = 96
      pen = canvas.getContext('2d',{willReadFrequently:true})
    }
    pen.clearRect(0,0,96,96)
    pen.font = (bold ? 'bold ' : '') + '64px Arial,"PingFang SC","Microsoft YaHei",sans-serif'
    pen.fillText(char,8,72)
    const advance = Math.round(1000 * Math.min(88,pen.measureText(char).width) / 64)
    const pixels = pen.getImageData(0,0,96,96).data, mask = new Uint8Array(96*12)
    for (let i=0;i<96*96;i++) if (pixels[i*4+3]>=96) mask[i>>3]|=128>>(i&7)
    let group = groups.at(-1)
    if (!group || group.chars.length>=220) {
      group = {ref:ctx.nextRef(),key:PDFName.of('Local'+groups.length),chars:[],widths:[],procs:{},images:{}}
      groups.push(group)
    }
    const index = group.chars.push(char), id = 'g'+index
    group.widths.push(advance)
    group.images[id] = ctx.register(ctx.flateStream(mask, {
      Type:'XObject',Subtype:'Image',Width:96,Height:96,BitsPerComponent:1,ImageMask:true,Decode:[1,0]
    }))
    group.procs[id] = ctx.register(ctx.flateStream(
      advance+' 0 -125 -375 1375 1125 d1\nq 1500 0 0 1500 -125 -375 cm /'+id+' Do Q\n'
    ))
    return {font:group,code:hex(index),advance:advance/1000}
  }
  function glyph(char,bold) {
    const table = cache[Number(bold)]
    if (!table.has(char)) {
      const font = fonts[Number(bold)]
      const item = allowed.has(char.codePointAt(0))
        ? {font,code:font.encodeText(char).asString(),advance:font.widthOfTextAtSize(char,1)}
        : localGlyph(char,bold)
      table.set(char,item)
    }
    return table.get(char)
  }
  function width(text,size,bold=false) {
    let w=0
    for (const c of text) w += glyph(c,bold).advance
    return w*size
  }
  function draw(page,text,x,y,size,color,bold=false,scale=1,italic=false) {
    let active, encoded='',advance=0
    function flush() {
      if (!encoded) return
      const key = active.key || PDFName.of(bold?'LetterBold':'Letter')
      page.node.setFontDictionary(key,active.ref)
      page.pushOperators(beginText(),setFillingColor(color),setFontAndSize(key,size),
        setTextMatrix(scale,0,italic?.18:0,1,x,y),showText(PDFHexString.of(encoded)),endText())
      x+=advance*size*scale
      encoded=''; advance=0
    }
    for (const c of text) {
      const item=glyph(c,bold)
      if (active!==item.font) flush()
      active=item.font; encoded+=item.code; advance+=item.advance
    }
    flush()
  }
  function finish() {
    for (const group of groups) {
      ctx.assign(group.ref,ctx.obj({
        Type:'Font',Subtype:'Type3',FontBBox:[-125,-375,1375,1125],
        FontMatrix:[0.001,0,0,0.001,0,0],CharProcs:group.procs,
        Resources:{XObject:group.images},FirstChar:1,LastChar:group.chars.length,
        Encoding:{Type:'Encoding',Differences:[1,...Object.keys(group.procs)]},
        Widths:group.widths,ToUnicode:ctx.register(ctx.flateStream(unicodeMap(group.chars)))
      }))
    }
    if (pen) pen.canvas.width=0
  }
  return {draw,width,finish}
}
