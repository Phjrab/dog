class MomoInput extends AudioWorkletProcessor {
  process(inputs){
    const input=inputs[0]?.[0]
    if(input){
      const data=new DataView(new ArrayBuffer(input.length*2))
      input.forEach((v,i)=>data.setInt16(i*2,Math.round(32767*Math.max(-1,Math.min(1,v))),true))
      this.port.postMessage(data.buffer,[data.buffer])
    }
    return true
  }
}
registerProcessor('momo-input',MomoInput)
