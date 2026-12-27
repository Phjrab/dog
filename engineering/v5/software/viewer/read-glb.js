// The offline viewer accepts local files too. Bound decoded work and references
// before giving a file to Three's loader. The dashboard validates independently.
export function check(bytes){
  function need(ok){if(!ok)throw Error('내장 텍스처가 있는 정적 GLB 2.0 파일을 확인해 주세요.')}
  need(bytes.byteLength>=32&&bytes.byteLength<=32*1024*1024)
  const v=new DataView(bytes),read=offset=>v.getUint32(offset,true)
  const n=read(12)
  need(read(0)===0x46546c67&&read(4)===2&&read(8)===v.byteLength&&read(16)===0x4e4f534a&&n<2*1024*1024&&n%4===0)
  need(28+n+read(n+20)===v.byteLength&&read(n+24)===0x004e4942)
  const doc=JSON.parse(new TextDecoder().decode(new Uint8Array(bytes,20,n)),(k,value)=>{
    need(!['uri','__proto__','constructor','prototype'].includes(k.toLowerCase()))
    return value
  })
  const views=doc.bufferViews,accessors=doc.accessors
  const integer=n=>Number.isSafeInteger(n)&&n>=0
  need(doc.asset.version==='2.0'&&doc.buffers.length===1&&doc.buffers[0].byteLength<=read(n+20))
  need(!doc.animations?.length&&!doc.skins?.length&&!doc.extensionsRequired?.length)
  need(doc.nodes.length<=512&&doc.meshes.length<=256&&views.length<=8192&&accessors.length<=8192)
  for(const b of views){
    const offset=b.byteOffset??0
    need(!b.extensions?.EXT_meshopt_compression&&b.buffer===0&&integer(offset)&&integer(b.byteLength)&&offset+b.byteLength<=read(n+20))
  }
  let total=0,vertices=0,faces=0,primitives=0,pixels=0
  for(const a of accessors){
    need(!a.sparse&&integer(a.count)&&a.count>0&&a.count<=2000000&&views[a.bufferView])
    total+=a.count
  }
  need(total<=5000000)
  const seen=new Set()
  function visit(i,depth){
    need(integer(i)&&depth<48&&!seen.has(i))
    seen.add(i)
    const node=doc.nodes[i]
    need(node&&!node.extensions?.EXT_mesh_gpu_instancing&&node.skin===undefined&&!node.weights)
    if(node.mesh!==undefined){
      for(const p of doc.meshes[node.mesh].primitives){
        const a=accessors[p.attributes.POSITION]
        need(a.componentType===5126&&a.type==='VEC3'&&!p.targets&&!p.extensions?.KHR_draco_mesh_compression&&(p.mode??4)===4)
        vertices+=a.count;primitives++
        faces+=p.indices===undefined?a.count:accessors[p.indices].count
        need(vertices<=2000000&&faces<=5000000&&primitives<=4096)
      }
    }
    for(const child of node.children||[])visit(child,depth+1)
  }
  need(doc.scenes?.length&&doc.scenes.length<=128)
  for(const scene of doc.scenes)for(const root of scene.nodes||[])visit(root,0)
  need(vertices>0&&vertices<=2000000)
  for(const image of doc.images||[]){
    const b=views[image.bufferView],off=n+28+(b.byteOffset||0)
    const get=(at)=>{need(at>=0&&at<b.byteLength);return v.getUint8(off+at)}
    const word=at=>(get(at)<<8)+get(at+1)
    let width=0,height=0
    if(word(0)===0x8950&&image.mimeType==='image/png'){
      need(b.byteLength>=24&&v.getUint32(off+4)===0x0d0a1a0a)
      width=v.getUint32(off+16);height=v.getUint32(off+20)
    }else if(word(0)===0xffd8&&image.mimeType==='image/jpeg'){
      for(let p=2;p+9<b.byteLength;){
        need(get(p)===255)
        if(get(p+1)===255){p++;continue}
        if([192,193,194].includes(get(p+1))){height=word(p+5);width=word(p+7);break}
        const len=word(p+2)
        need(len>=2);p+=2+len
      }
    }else if(image.mimeType==='image/webp'&&v.getUint32(off)===0x52494646&&v.getUint32(off+8)===0x57454250){
      const kind=get(15)
      if(kind===88){width=1+get(24)+(get(25)<<8)+(get(26)<<16);height=1+get(27)+(get(28)<<8)+(get(29)<<16)}
      if(kind===76){const packed=v.getUint32(off+21,true);width=(packed&16383)+1;height=((packed>>>14)&16383)+1}
      if(kind===32){width=v.getUint16(off+26,true)&16383;height=v.getUint16(off+28,true)&16383}
    }
    pixels+=width*height
    need(width&&height&&width<=4096&&height<=4096&&pixels<=32000000)
  }
}
