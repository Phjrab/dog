'use strict'
// Align monotonic clocks per response. No extrapolation past a delivered target.
;((root)=>{
  const limits=[4,4,7,6]
  function pose(packet,received,now){
    if(!packet||packet.stale||packet.phase!=='playing'||!['simulation','usb'].includes(packet.mode)||
       now<received||now-received>300||!Number.isFinite(packet.now_ms))return null
    const seq=packet.samples
    if(!Array.isArray(seq)||!seq.length||seq.length>12)return null
    let prior=-Infinity
    for(const row of seq){
      if(!Array.isArray(row)||row.length!==5||!row.every(Number.isFinite)||
         row[0]<=prior||row[0]>packet.now_ms||limits.some((max,i)=>Math.abs(row[i+1])>max))return null
      prior=row[0]
    }
    if(packet.now_ms-prior>150)return null
    const target=packet.now_ms-110+now-received
    let left=seq[0]
    if(target<=left[0])return left.slice(1)
    for(let i=1;i<seq.length;i++){
      const right=seq[i]
      if(target<=right[0]){
        const weight=(target-left[0])/(right[0]-left[0])
        return limits.map((_,j)=>left[j+1]+(right[j+1]-left[j+1])*weight)
      }
      left=right
    }
    return left.slice(1)
  }
  root.MomoSample=pose
})(globalThis)
