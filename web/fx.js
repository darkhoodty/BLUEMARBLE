'use strict';
// Presentation only: random sparks and sounds never participate in game decisions.
window.MarbleFX = (() => {
  const get = id => document.getElementById(id);
  const preference = (key, fallback) => { try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; } };
  const media = matchMedia('(prefers-reduced-motion: reduce)');
  let simple = preference('marble-motion', media.matches ? 'simple' : 'full') === 'simple';
  let audible = preference('marble-sound', 'off') === 'on';
  let audio, canvas, ctx, frame = 0, lastTime = 0, particles = [];
  let width = innerWidth, height = innerHeight;
  const palette = {good:'#96f0b6', bad:'#ff916d', neutral:'#f5d68a', water:'#7ae0f5'};
  function save(key, value) { try { localStorage.setItem(key, value); } catch {} }
  function syncSettings() {
    document.body.classList.toggle('simple-motion', simple);
    get('motion-toggle').textContent = simple ? '연출 · 간결' : '연출 · 화려';
    get('motion-toggle').setAttribute('aria-pressed', String(!simple));
    get('sound-toggle').textContent = audible ? '소리 · 켜짐' : '소리 · 꺼짐';
    get('sound-toggle').setAttribute('aria-pressed', String(audible));
  }
  function unlockAudio() {
    if (!audible) return;
    try { audio ||= new (window.AudioContext || window.webkitAudioContext)(); audio.resume().catch(() => {}); } catch {}
  }
  function sound(kind) {
    if (!audible || !audio || audio.state !== 'running') return;
    const notes = {tick:[340,230,.045], roll:[170,75,.10], hit:[125,35,.23], build:[420,820,.20], good:[520,1040,.28], break:[100,26,.32], survive:[660,1100,.32], water:[200,90,.36], bad:[180,80,.22]};
    const [start,end,duration] = notes[kind] || notes.tick;
    const osc = audio.createOscillator(), gain = audio.createGain(), now = audio.currentTime;
    osc.type = ['hit','break','roll'].includes(kind) ? 'triangle' : 'sine';
    osc.frequency.setValueAtTime(start, now); osc.frequency.exponentialRampToValueAtTime(end, now+duration);
    gain.gain.setValueAtTime(.0001,now); gain.gain.exponentialRampToValueAtTime(.065,now+.008); gain.gain.exponentialRampToValueAtTime(.0001,now+duration);
    osc.connect(gain); gain.connect(audio.destination); osc.start(now); osc.stop(now+duration+.02);
    osc.onended = () => { osc.disconnect(); gain.disconnect(); };
  }
  function resize() {
    width=innerWidth; height=innerHeight;
    if (!canvas) return;
    const ratio=Math.min(devicePixelRatio || 1,2);
    canvas.width=width*ratio; canvas.height=height*ratio; ctx.setTransform(ratio,0,0,ratio,0,0);
  }
  function draw(time) {
    const dt=Math.min((time-lastTime)/1000,.04); lastTime=time;
    ctx.clearRect(0,0,width,height);
    particles=particles.filter(p=>p.life>0);
    for(const p of particles) {
      p.life-=dt; p.x+=p.vx*dt; p.y+=p.vy*dt; p.vy+=p.gravity*dt; p.rotation+=p.spin*dt;
      ctx.save(); ctx.globalAlpha=Math.max(0,p.life/p.max); ctx.translate(p.x,p.y); ctx.rotate(p.rotation); ctx.fillStyle=p.color;
      if(p.round){ctx.beginPath();ctx.arc(0,0,p.size,0,Math.PI*2);ctx.fill();}else ctx.fillRect(-p.size/2,-p.size/2,p.size,p.size*1.6);
      ctx.restore();
    }
    frame=particles.length ? requestAnimationFrame(draw) : 0;
  }
  function burst(color=palette.neutral,x=width/2,y=height/2,count=44) {
    if(!canvas) { canvas=get('fx-canvas');ctx=canvas.getContext('2d');resize(); }
    if(!ctx) return;
    const total=simple ? Math.min(count,9) : count;
    for(let i=0;i<total;i++) {
      const angle=Math.random()*Math.PI*2, speed=70+Math.random()*260, life=.45+Math.random()*.65;
      particles.push({x,y,vx:Math.cos(angle)*speed,vy:Math.sin(angle)*speed-70,gravity:200,life,max:life,color,size:2+Math.random()*5,rotation:0,spin:Math.random()*8-4,round:i%4===0});
    }
    particles=particles.slice(-220);
    if(!frame) {lastTime=performance.now();frame=requestAnimationFrame(draw);}
  }
  function center(element) {
    if(!element) return {x:width/2,y:height/2};
    const rect=element.getBoundingClientRect(); return {x:rect.x+rect.width/2,y:rect.y+rect.height/2};
  }
  function animate(element,frames,options) {
    if(!element) return Promise.resolve();
    return element.animate(frames,{...options,duration:options.duration || 350}).finished.catch(()=>{});
  }
  function impact(strength=1,element=get('game')) {
    if(simple || !element) return;
    const d=Math.min(7,strength*3);
    animate(element,[{translate:'0 0'},{translate:-d+'px '+d/2+'px'},{translate:d+'px '+-d/2+'px'},{translate:-d/2+'px 1px'},{translate:'0 0'}],{duration:220,easing:'ease-out'});
  }
  function pulse(element,tone='neutral') {
    if(!element) return;
    const color=palette[tone] || tone;
    animate(element,[{boxShadow:'inset 0 0 0 3px '+color,filter:'brightness(1.3)'},{boxShadow:'inset 0 0 0 0 transparent',filter:'brightness(1)'}],{duration:simple?200:650});
  }
  function floatText(text,element,tone='neutral') {
    const pos=center(element),label=document.createElement('div');
    label.className='fx-label '+tone; label.textContent=text;label.style.left=pos.x+'px';label.style.top=pos.y+'px';
    get('fx-hud').append(label);
    label.style.transform='translateX(-50%)';
    const frames=simple?[{opacity:0},{opacity:1,offset:.1},{opacity:1,offset:.8},{opacity:0}]:[{opacity:0,transform:'translate(-50%,0) scale(.8)'},{opacity:1,transform:'translate(-50%,-25px) scale(1)',offset:.2},{opacity:1,offset:.7},{opacity:0,transform:'translate(-50%,-55px) scale(.95)'}];
    animate(label,frames,{duration:1100}).then(()=>label.remove());
  }
  function diceFace(value) {
    const positions={1:[5],2:[1,9],3:[1,5,9],4:[1,3,7,9],5:[1,3,5,7,9],6:[1,3,4,6,7,9]};
    return '<span class="die" role="img" aria-label="주사위 '+value+'">'+Array.from({length:9},(_,i)=>'<i class="pip '+(positions[value].includes(i+1)?'on':'')+'"></i>').join('')+'</span>';
  }
  function shatter(element,text,color=palette.bad) {
    const pos=center(element);
    if(simple){element.textContent='파괴';sound('break');return;}
    element.textContent='';
    // Slice the actual probability lettering into shards instead of just dropping characters.
    for(let i=0;i<12;i++) {
      const shard=document.createElement('span');shard.className='probability-shard';shard.textContent=text;
      const column=i%4,row=Math.floor(i/4);
      shard.style.clipPath='inset('+row*33.33+'% '+(3-column)*25+'% '+(2-row)*33.33+'% '+column*25+'%)';
      element.append(shard);
      animate(shard,[{transform:'translate(0,0)',opacity:1},{transform:'translate('+((column-1.5)*65)+'px,'+((row-1)*70+50)+'px) rotate('+((column-1.5)*30)+'deg)',opacity:0}],{duration:simple?180:650,fill:'forwards'});
    }
    burst(color,pos.x,pos.y,simple?8:38);sound('break');impact(1.5);
  }
  function clear() { particles=[];get('fx-hud').replaceChildren(); }
  get('sound-toggle').onclick=()=>{audible=!audible;save('marble-sound',audible?'on':'off');syncSettings();unlockAudio();sound('good');};
  get('motion-toggle').onclick=()=>{simple=!simple;save('marble-motion',simple?'simple':'full');syncSettings();};
  document.addEventListener('pointerdown',unlockAudio,{passive:true});
  media.addEventListener('change',event=>{if(event.matches){simple=true;syncSettings();}});
  addEventListener('resize',resize); syncSettings();
  return {get simple(){return simple;},sound,burst,center,animate,impact,pulse,floatText,diceFace,shatter,clear,palette};
})();
