import React from 'react'
import {createRoot} from 'react-dom/client'
import { Tldraw, createShapeId, toRichText, serializeTldrawJson } from 'tldraw'
import 'tldraw/tldraw.css'
const stage = document.getElementById('root')
createRoot(stage).render(<Tldraw hideUi onMount={editor => {

function createArrowBetweenShapes(from,to) {
 const a=editor.getShapePageBounds(from)
 const b=editor.getShapePageBounds(to)
 const vertical=b.y>a.y+10
 const x=vertical?a.midX:a.maxX+3
 const y=vertical?a.maxY+3:a.midY
 editor.createShape({type:'arrow',x,y,props:{start:{x:0,y:0},end:{x:vertical?0:b.x-x-2,y:vertical?b.y-y-2:0},arrowheadEnd:'arrow',size:'s',dash:'solid',color:'grey'}})
}
function box(id,label,x,y,w,h,color,size='s') {
 const shapeId=createShapeId(id)
 editor.createShape({id:shapeId,type:'geo',x,y,props:{geo:'rectangle',w,h,color,fill:'semi',size,font:'sans',dash:'solid',richText:toRichText(label)}})
 return shapeId
}
box('app','CURRENT • APPLICATION SOURCE SCAN',0,0,960,48,'blue','m')
const a=box('input','GitHub or fixture\nPin source snapshot',0,78,208,84,'blue')
const b=box('parse','Tree-sitter\nParse code and build graph',247,78,208,84,'blue')
const c=box('check','INVARIANT\nCheck rules and evidence',494,78,208,84,'blue')
const d=box('report','Dashboard and Studio\nReview, compare, export',741,78,219,84,'blue')
const e=box('model','Optional Gemma review\nVerified references',494,193,208,82,'violet')
createArrowBetweenShapes(a,b);createArrowBetweenShapes(b,c);createArrowBetweenShapes(c,d);createArrowBetweenShapes(c,e)
box('net','PROPOSED • PACKET TRACER FILE EXAMINATION',0,310,960,48,'orange','m')
const f=box('pkt','Upload .pkt\nCheck size and record hash',0,388,208,84,'orange')
const g=box('xml','Isolated decoder\nValidate extracted XML',247,388,208,84,'orange')
const h=box('topo','Normalize devices, links\nand configurations',494,388,208,84,'orange')
const i=box('policy','Check configurations\nReport evidence and gaps',741,388,219,84,'orange')
createArrowBetweenShapes(f,g);createArrowBetweenShapes(g,h);createArrowBetweenShapes(h,i)
editor.zoomToFit()

window.exportGuide = async () => {
 await document.fonts.ready
 const {blob} = await editor.toImage([...editor.getCurrentPageShapeIds()], {format:'png',background:true,padding:12,scale:2})
 const encode = file => new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(file)})
 return {png:await encode(blob), snapshot:await serializeTldrawJson(editor)}
}
}} />)
