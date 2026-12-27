'use strict'
// Shared rig inspector for the signed-in studio and the disconnected viewer.
// All changes are visual, except for an explicit save to the model's metadata.
;(()=>{
  const axes=['좌우','높이','앞뒤']
  window.MomoJoints=(box,viewer,save)=>{
    box.innerHTML=`
      <div class="joint-status">
        <strong></strong><button class="adjust" type="button" aria-expanded="false">관절 조정</button>
      </div>
      <p class="joint-tip"></p>
      <div class="joint-panel" hidden>
        <div class="joint-top"><span>얼굴 방향</span><button type="button" class="rotate">90° 돌리기</button>
          <button type="button" class="auto">자동으로 다시 맞추기</button></div>
        <div class="landmarks"></div>
        <p>옆에서 보며 목과 꼬리가 몸통에 이어지는 지점을 맞춰 주세요. 움직임 범위는 함께 움직일 부분의 크기예요.</p>
        <div class="joint-buttons"><button type="button" class="undo">취소</button><button type="button" class="commit"></button></div>
      </div>`
    const find=s=>box.querySelector(s),panel=find('.joint-panel'),toggle=find('.adjust')
    const form=find('.landmarks')
    let original=null,auto=false,raf=0,locked=false
    for(const part of ['neck','tail']){
      const block=document.createElement('fieldset')
      block.dataset.part=part
      const tail=part==='tail'
      block.innerHTML='<legend>'+(tail?'꼬리':'목')+'</legend>'
      if(tail)block.insertAdjacentHTML('beforeend','<label class="include"><input type="checkbox">꼬리 사용</label>')
      for(const [i,label] of [...axes,'움직임 범위'].entries()){
        block.insertAdjacentHTML('beforeend','<label>'+label+'<input type="range" aria-label="'+(tail?'꼬리':'목')+' '+label+'" min="'+(i===3?40:0)+'" max="'+(i===3?250:100)+'"><output></output></label>')
      }
      form.append(block)
    }
    const include=find('.include input'),saveButton=find('.commit')
    saveButton.textContent=save?'적용하고 저장':'이 화면에 적용'
    function status(){
      const s=viewer.stats
      find('.joint-status strong').textContent=s.head?(s.tail?'목과 꼬리 연결됨':'목만 연결됨'):'관절 위치 확인 필요'
      find('.joint-tip').textContent=!s.tail?'꼬리를 구분하기 어려워요. 꼬리가 보이면 관절 조정에서 켜 주세요.':
        s.uncertain?'얼굴 방향과 관절 위치를 확인해 주세요.':s.named?'모델에 표시된 부위에 맞췄어요.':'모델 형상에서 위치를 추정했어요. 움직임을 먼저 확인해 주세요.'
    }
    function refresh(){
      include.checked=!!viewer.config.tail
      for(const section of form.children){
        const field=section.dataset.part,size=field==='tail'?'tailSize':'headSize'
        const point=viewer.config[field]||[.5,.43,.22]
        section.querySelectorAll('input[type=range]').forEach((slider,i)=>{
          slider.value=Math.round((i===3?viewer.config[size]:point[i])*100)
          slider.nextElementSibling.value=slider.value+'%'
          slider.disabled=field==='tail'&&!include.checked
        })
      }
      status()
    }
    function adjust(){
      cancelAnimationFrame(raf);raf=0
      const rig=structuredClone(viewer.config)
      for(const section of form.children){
        const values=[...section.querySelectorAll('input[type=range]')].map(x=>Number(x.value)/100)
        rig[section.dataset.part==='tail'?'tailSize':'headSize']=values.pop()
        rig[section.dataset.part]=section.dataset.part==='tail'&&!include.checked?null:values
      }
      viewer.fit(rig);auto=false;refresh()
    }
    form.oninput=()=>{cancelAnimationFrame(raf);raf=requestAnimationFrame(adjust)}
    function fit(config){cancelAnimationFrame(raf);raf=0;viewer.fit(config);refresh()}
    function finish(revert){
      if(!panel.hidden&&revert)fit(original)
      panel.hidden=true;original=null
      toggle.setAttribute('aria-expanded','false')
      viewer.edit(false)
    }
    toggle.onclick=()=>{
      if(!panel.hidden)return finish(true)
      original=structuredClone(viewer.config);auto=false
      toggle.setAttribute('aria-expanded','true')
      panel.hidden=false;viewer.edit(true);refresh()
    }
    find('.rotate').onclick=()=>{
      const directions=['+z','+x','-z','-x']
      fit(viewer.guess(directions[(directions.indexOf(viewer.config.front)+1)%4]))
      auto=false
    }
    find('.auto').onclick=()=>{fit(null);auto=true}
    find('.undo').onclick=()=>finish(true)
    saveButton.onclick=async()=>{
      if(locked)return
      if(raf)adjust()
      locked=panel.inert=toggle.disabled=true
      try{
        if(save)await save(auto?null:viewer.config)
        finish(false)
      }catch(e){find('.joint-tip').textContent=e.message}
      finally{locked=panel.inert=toggle.disabled=false}
    }
    refresh()
    return {
      close(){if(!panel.hidden)finish(true)},
      reset(rig){finish(false);fit(rig)},
      dispose(){cancelAnimationFrame(raf);box.replaceChildren()}
    }
  }
})()
