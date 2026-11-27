'use strict';
const $ = id => document.getElementById(id);
const token = document.querySelector('meta[name="game-token"]').content;
const countryCodes = {1:'TW',3:'CN',4:'PH',6:'SG',7:'EG',9:'TR',11:'GR',12:'DK',13:'SE',14:'CH',15:'DE',17:'CA',19:'AR',20:'BR',21:'AU',22:'US',23:'PT',25:'ES',27:'JP',28:'FR',29:'IT',30:'GB',31:'KR'};
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
let data = null, selected = 0, generation = -1, seen = 0, epoch = 0;
let eventQueue = [], busy = false, sending = false, auto = false, autoAt = 0;
let positions = [], moving = false, modalKind = '', chartStock = 0;
let lastSnapshot = '', lastTurn = '', scheduleEnd = -1, scheduleStart = 0;
let activeSkip = null;
const FX = window.MarbleFX;
$('dice').innerHTML = FX.diceFace(1) + FX.diceFace(1);
$('skip-effect').onclick = () => activeSkip?.();

// Local SVG flags: no CDN, remote font, npm package, or internet connection required.
function flag(city) {
  const code = countryCodes[city];
  if (!code) return '';
  const rect = (x,y,w,h,c) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}"/>`;
  const circle = (x,y,r,c) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
  const stripes = (colors,vertical=false) => colors.map((c,i)=>vertical?rect(i*60/colors.length,0,60/colors.length,40,c):rect(0,i*40/colors.length,60,40/colors.length,c)).join('');
  const cross = (base,color,x=22) => rect(0,0,60,40,base)+rect(x,0,7,40,color)+rect(0,17,60,7,color);
  const union = rect(0,0,60,40,'#173b83')+'<path d="M0 0L60 40M60 0L0 40" stroke="white" stroke-width="7"/><path d="M0 0L60 40M60 0L0 40" stroke="#d42b3e" stroke-width="2"/>'+rect(25,0,10,40,'white')+rect(0,15,60,10,'white')+rect(27,0,6,40,'#d42b3e')+rect(0,17,60,6,'#d42b3e');
  let svg = rect(0,0,60,40,'white');
  switch(code) {
    case 'TW':svg=rect(0,0,60,40,'#df3545')+rect(0,0,28,22,'#154996')+circle(14,11,6,'white');break;
    case 'CN':svg=rect(0,0,60,40,'#dc2638')+'<text x="6" y="18" fill="#ffe15e" font-size="17">★</text>';break;
    case 'PH':svg=stripes(['#234caa','#df3545'])+'<path d="M0 0L28 20L0 40" fill="white"/>'+circle(9,20,4,'#f8cf39');break;
    case 'SG':svg=stripes(['#df3545','white'])+circle(12,10,7,'white')+circle(15,9,6,'#df3545');break;
    case 'EG':svg=stripes(['#d6293e','white','#202020'])+circle(30,20,3,'#ccaa42');break;
    case 'TR':svg=rect(0,0,60,40,'#dc2638')+circle(25,20,11,'white')+circle(29,18,9,'#dc2638')+'<text x="36" y="25" fill="white" font-size="14">★</text>';break;
    case 'GR':svg=stripes(Array.from({length:9},(_,i)=>i%2?'white':'#2478be'))+rect(0,0,22,22,'#2478be')+rect(9,0,4,22,'white')+rect(0,9,22,4,'white');break;
    case 'DK':svg=cross('#cc253e','white');break;
    case 'SE':svg=cross('#216db1','#ffd244');break;
    case 'CH':svg=rect(0,0,60,40,'#da3542')+rect(26,8,8,24,'white')+rect(18,16,24,8,'white');break;
    case 'DE':svg=stripes(['#252525','#cf2b3d','#f5c644']);break;
    case 'CA':svg=stripes(['#d83243','white','#d83243'],true)+'<path d="M30 8L33 17L39 14L36 25L31 28L31 34L29 34L29 28L24 25L21 14L27 17Z" fill="#d83243"/>';break;
    case 'AR':svg=stripes(['#77b9df','white','#77b9df'])+circle(30,20,4,'#ecbd42');break;
    case 'BR':svg=rect(0,0,60,40,'#21975f')+'<path d="M30 3L56 20L30 37L4 20Z" fill="#f6d14c"/>'+circle(30,20,10,'#22569a');break;
    case 'AU':svg=rect(0,0,60,40,'#163e85')+'<g transform="scale(.5)">'+union+'</g><text x="40" y="29" fill="white" font-size="15">✦</text>';break;
    case 'US':svg=stripes(Array.from({length:13},(_,i)=>i%2?'white':'#d43b4b'))+rect(0,0,27,22,'#234682')+'<text x="3" y="15" fill="white" font-size="10">✦✦✦</text>';break;
    case 'PT':svg=rect(0,0,24,40,'#25764d')+rect(24,0,36,40,'#d22f40')+circle(24,20,8,'#f0c24a')+rect(21,15,6,10,'#dd3544');break;
    case 'ES':svg=rect(0,0,60,40,'#ca2b40')+rect(0,10,60,20,'#f5cd49');break;
    case 'JP':svg+=circle(30,20,11,'#ce3047');break;
    case 'FR':svg=stripes(['#2250a3','white','#df3e4c'],true);break;
    case 'IT':svg=stripes(['#279565','white','#d9444b'],true);break;
    case 'GB':svg=union;break;
    case 'KR':svg+=circle(30,20,10,'#cc3e51')+'<path d="M20 20A10 10 0 0 0 40 20A5 5 0 0 0 30 20A5 5 0 0 1 20 20" fill="#296bb2"/><path d="M9 8L16 4M8 11L15 7M44 33L51 29M45 36L52 32M45 7L52 11M44 10L51 14M8 29L15 33M9 26L16 30" stroke="#253037" stroke-width="2"/>';break;
  }
  return `<svg class="flag" role="img" aria-label="${code} 국기" viewBox="0 0 60 40">${svg}</svg>`;
}
const escapeHTML = value => String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function coordinate(i) { return i<=8?[8-i,8]:i<=16?[0,16-i]:i<=24?[i-16,0]:[8,i-24]; }
function buildings(level) { return `<div class="buildings">${Array.from({length:level},(_,i)=>`<i class="building b${i+1}" data-level="${i+1}"></i>`).join('')}</div>`; }
const eventInfo = {
  land_rise:{name:'땅값 상승',tone:'good',description:'통행료 2배',timed:true},
  tourism_boom:{name:'관광객 증가',tone:'good',description:'통행료 2배',timed:true},
  flood:{name:'침수',tone:'bad',description:'통행료를 받지 못합니다.',timed:true},
  tsunami:{name:'지진해일 침수',tone:'bad',description:'건물은 유지되며 통행료가 중단됩니다.',timed:true},
  price_crash:{name:'집값 폭락',tone:'bad',description:'통행료를 받지 못합니다.',timed:true},
  earthquake:{name:'지진',tone:'bad',description:'호텔 30% → 빌딩 50% → 별장 70% 순서로 파괴 판정합니다.'},
  war:{name:'전쟁',tone:'bad',description:'지역 전쟁은 전부 파괴, 세계전쟁은 확률 파괴입니다.'},
  missile:{name:'미사일 공격',tone:'bad',description:'건물 파괴 판정이 적용되었습니다.'},
  asteroid:{name:'소행성 충돌',tone:'bad',description:'건물을 전부 파괴하고 관광객 증가 효과를 남깁니다.'},
  festival:{name:'세계 문화 축제',tone:'good',description:'통행료 1.5배',timed:true},
  urban_renewal:{name:'도시 재건 지원',tone:'good',description:'건설비 50% 할인',timed:true},
  recession:{name:'경기 침체',tone:'bad',description:'통행료 50% 감소',timed:true},
  recovery:{name:'긴급 복구',tone:'good',description:'도시의 통행료 감소·중단 효과를 해제합니다.'},
  relief:{name:'재도약 지원금',tone:'good',description:'자산이 적은 플레이어에게 지원금을 지급합니다.'}
};
function infoFor(type) {
  const info=data?.event_catalog?.[type] || eventInfo[type] || {name:'세계 소식',tone:'neutral',description:''};
  return {...info,icon:info.icon || ({good:'↑',bad:'↓',neutral:'◇'})[info.tone] || '◇'};
}
function eventsForCity(state,city) {
  return (state.active_events || []).filter(e=>Number(e.city)===city && e.turns_left>0);
}
function incidentForCity(state,city) {
  return [...(state.city_news || [])].reverse().find(e=>Number(e.city)===city) || null;
}
function stockSpark(stock) {
  const values=stock.history.slice(-12),low=Math.min(...values),range=Math.max(1,Math.max(...values)-low);
  const points=values.map((value,i)=>(2+i*42/Math.max(1,values.length-1))+','+(22-(value-low)/range*19)).join(' ');
  const up=values.length<2 || values.at(-1)>=values.at(-2);
  return '<svg class="stock-spark" viewBox="0 0 46 25" aria-hidden="true"><polyline points="'+points+'" fill="none" stroke="'+(up?'#98ddb0':'#f1a389')+'" stroke-width="1.8"/></svg>';
}
function toast(message) { $('toast').textContent=message; $('toast').hidden=false; clearTimeout(toast.timer); toast.timer=setTimeout(()=>$('toast').hidden=true,4500); }
async function api(path, body) {
  const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Game-Token':token},body:JSON.stringify(body)});
  const result=await response.json(); if(!response.ok) throw new Error(result.error||'요청 실패'); return result;
}
async function start(mode) {
  $('lobby-error').textContent='';
  try { await api('/api/start',{mode,port:Number($('port').value),address:$('address').value.trim()}); await poll(); }
  catch(e){$('lobby-error').textContent=e.message;}
}
$('solo').onclick=()=>start('solo'); $('host').onclick=()=>start('host'); $('join').onclick=()=>start('join');
$('leave').onclick=async()=>{auto=false;try{await api('/api/leave',{});await poll();}catch(e){toast(e.message);}};
function currentPlayer(){return data.mode==='solo'?data.state.turn:data.me;}
function allowed(action) {
  if(!data?.state||!data.connected||busy||moving||sending||data.state.winner!==null)return false;
  const s=data.state, who=currentPlayer(),p=s.players[who],i=p.pos,t=data.board[i];
  if(s.turn!==who)return false;
  const manage=s.phase==='manage';
  return {roll:s.phase==='roll',end:['manage','travel'].includes(s.phase),buy:manage&&t.kind==='city'&&s.owners[i]===-1&&p.money>=t.price,
    build:manage&&s.owners[i]===who&&s.levels[i]<3&&p.money>=(s.city_stats?.[i]?.build_cost ?? t.build),travel:s.phase==='travel'&&selected!==24&&p.money>=10,
    use_pass:s.phase==='rent'&&p.passes>0,pay_rent:s.phase==='rent',missile:manage&&p.missiles>0&&data.board[selected].kind==='city',
    stock_buy:['roll','manage','travel'].includes(s.phase),stock_sell:['roll','manage','travel'].includes(s.phase)}[action]||false;
}
async function action(action,target=selected){
  if(!allowed(action))return;
  sending=true; renderControls();
  try{await api('/api/action',{action,target});}catch(e){toast(e.message);}finally{sending=false;}
}
document.querySelectorAll('[data-action]').forEach(b=>b.onclick=()=>action(b.dataset.action));
function renderControls(){
  if(!data?.state)return;
  document.querySelectorAll('[data-action]').forEach(b=>b.disabled=!allowed(b.dataset.action));
  $('cheats').disabled=busy||moving||sending;
  $('rent-actions').hidden=data.state.phase!=='rent';$('travel').hidden=data.state.phase!=='travel';
  document.querySelectorAll('.stock-row button').forEach(b=>{const i=Number(b.dataset.index),buy=b.dataset.trade==='stock_buy';b.disabled=!allowed(b.dataset.trade)||(buy?data.state.players[currentPlayer()].money<data.state.stocks[i].price:!data.state.stock_holdings[currentPlayer()][i]);});
}
function render(){
  $('status').textContent=data.status||'여행을 시작하세요';
  $('ips').textContent='내 IP: '+(data.ips.join(', ')||'확인할 수 없음');
  const s=data.state;
  $('lobby').hidden=!!s; $('game').hidden=!s; $('leave').hidden=!s;
  if(!s)return;
  const who=currentPlayer(),p=s.players[who];
  $('turn-count').textContent='TURN '+String(s.turn_count+1).padStart(2,'0');
  $('turn-name').textContent=s.winner===null?'P'+(s.turn+1)+'의 차례':'P'+(s.winner+1)+' 승리!';
  const turnKey=s.turn_count+':'+s.turn;
  if(lastTurn!==turnKey){if(lastTurn)FX.pulse(document.querySelector('.round'));lastTurn=turnKey;}
  $('identity').textContent=data.mode==='solo'?'SOLO TEST · P'+(who+1):'MY PORTFOLIO · P'+(who+1);
  $('money').innerHTML=data.mode==='solo'?'∞<small>무한 자금</small>':p.money.toLocaleString()+'<small>만원</small>';
  $('player-status').textContent=p.laps+'바퀴 완료 · 무인도 휴식 '+p.jail+'턴';
  $('passes').textContent=p.passes; $('missiles').textContent=p.missiles;
  $('phase').textContent=({roll:'주사위를 굴리세요',manage:'구매 · 건설 · 투자',travel:'목적지를 선택하세요',rent:'통행료를 처리하세요',over:'게임 종료'})[s.phase];
  const left=Math.max(0,s.next_news_turn-s.turn_count),clock=document.querySelector('.news-clock');
  if(scheduleEnd!==s.next_news_turn){scheduleEnd=s.next_news_turn;scheduleStart=s.turn_count;}
  $('countdown').textContent=left+'턴 후';
  clock.classList.toggle('soon',left<=2);
  clock.style.setProperty('--news-progress',Math.min(100,100*(1-left/Math.max(1,scheduleEnd-scheduleStart)))+'%');
  $('fund').textContent='사회복지기금 '+s.fund+'만원';
  $('cheats').hidden=data.mode!=='solo';
  if(s.news) {
    const n=s.news,newsKey=n.turn+':'+n.headline;
    if($('news').dataset.key!==newsKey) {
      $('news').dataset.key=newsKey;
      $('news').innerHTML='<span class="news-flag">'+(n.city!=null?flag(n.city):'')+'</span><span class="eyebrow">LIVE · WORLD NEWS</span><h3>'+escapeHTML(n.headline)+'</h3><p>'+escapeHTML(n.body)+'</p>';
      FX.pulse($('news'),infoFor(n.target).tone);
    }
  }
  $('board').innerHTML=data.board.map((t,i)=>{
    const [x,y]=coordinate(i),events=eventsForCity(s,i),flood=events.some(e=>['flood','tsunami'].includes(e.type));
    const good=events.some(e=>infoFor(e.type).tone==='good'),bad=events.some(e=>infoFor(e.type).tone==='bad');
    const markers=events.map(e=>{
      const info=infoFor(e.type),label=info.name+': '+info.description+' · '+e.turns_left+'턴 남음';
      return '<span class="event-marker '+info.tone+'" title="'+escapeHTML(label)+'" aria-label="'+escapeHTML(label)+'">'+escapeHTML(info.icon)+'</span>';
    }).join('');
    const icon=t.kind==='city'?flag(i):({start:'↗',card:'✦',tax:'◈',fund:'◈',travel:'✈',island:'⚓'})[t.kind];
    return '<button id="tile-'+i+'" class="tile '+(t.kind!=='city'?'special ':'')+'owner-'+s.owners[i]+(i===selected?' selected':'')+(flood?' flood':'')+(good?' has-buff':'')+(bad?' has-debuff':'')+'" style="grid-column:'+(x+1)+';grid-row:'+(y+1)+'" title="'+escapeHTML(t.name)+'"><strong>'+icon+'</strong><strong>'+escapeHTML(t.name)+'</strong><small>'+(t.kind==='city'?t.price+'만원':'')+'</small><span class="tile-markers">'+markers+'</span>'+buildings(s.levels[i])+'</button>';
  }).join('');
  data.board.forEach((_,i)=>$('tile-'+i).onclick=()=>{selected=i;FX.sound('tick');render();});
  const t=data.board[selected],owner=s.owners[selected],stats=s.city_stats?.[selected];
  const ownership=owner<0?'미소유':'P'+(owner+1)+' 소유 · '+['대지','별장','빌딩','호텔'][s.levels[selected]];
  const tileEvents=eventsForCity(s,selected),incident=incidentForCity(s,selected);
  const stateDescription=tileEvents.length?tileEvents.map(e=>{
    const info=infoFor(e.type);
    return '<span class="active-effect '+info.tone+'"><b>'+escapeHTML(info.icon+' '+info.name)+'</b><br>'+escapeHTML(info.description)+'<small class="effect-duration">'+e.turns_left+'턴 남음</small></span>';
  }).join(''):'<span class="no-effect">지속 효과 없음</span>';
  let detail=({card:'황금열쇠 카드를 뽑습니다.',start:'한 바퀴를 돌 때마다 보너스 증가',travel:'원하는 칸으로 이동',island:'2턴 휴식',tax:'기금 납부',fund:'기금 수령'})[t.kind]||'';
  if(t.kind==='city') {
    detail='<small>땅값 '+t.price+'만원 · '+ownership+'</small><div class="selection-stats"><span>현재 통행료<b>'+(stats?.rent ?? '—')+'<small>만원</small></b></span><span>건설비<b>'+(stats?.build_cost ?? t.build)+'<small>만원</small></b></span></div><div class="tile-effects"><strong>현재 효과</strong>'+stateDescription+'</div>';
    if(incident)detail+='<div class="recent-incident">최근 소식 · '+escapeHTML(incident.headline)+'<br>'+escapeHTML(incident.body)+'</div>';
  }
  $('selection').innerHTML='<div class="selection-body">'+flag(selected)+'<div><strong>'+escapeHTML(t.name)+'</strong>'+detail+'</div></div>';
  $('stock-list').innerHTML=s.stocks.map((stock,i)=>{
    const previous=stock.history.at(-2) ?? stock.price,delta=stock.price-previous;
    return '<div class="stock-row">'+flag(stock.city)+'<div class="stock-name">'+escapeHTML(data.board[stock.city].name)+'<small>'+s.stock_holdings[who][i]+'주 보유</small></div>'+stockSpark(stock)+'<div><b>'+stock.price+'</b><small class="stock-change '+(delta>=0?'up':'down')+'">'+(delta>=0?'+':'')+delta+'</small></div><button data-trade="stock_buy" data-index="'+i+'" aria-label="'+escapeHTML(stock.name)+' 매수">+</button><button data-trade="stock_sell" data-index="'+i+'" aria-label="'+escapeHTML(stock.name)+' 매도">−</button></div>';
  }).join('');
  document.querySelectorAll('[data-trade]').forEach(b=>b.onclick=()=>action(b.dataset.trade,Number(b.dataset.index)));
  renderControls();
  // The dice animation owns movement when its authoritative event is queued.
  if(!busy&&!moving&&!eventQueue.length)moveTokens();
  if(modalKind==='stocks'&&$('modal').open)renderChart();
  if(modalKind==='logs'&&$('modal').open)$('modal-content').innerHTML=s.logs.map(l=>'<div class="log-entry">'+escapeHTML(l)+'</div>').join('');
}
function placeToken(who,pos){const [x,y]=coordinate(pos),el=$('token-'+who);if(el){el.style.left=`${(x+.28+who*.44)*100/9}%`;el.style.top=`${(y+.82)*100/9}%`;}}
async function moveTokens(destinations=null){
  if(moving||!data?.state)return;
  const localEpoch=epoch;
  if(positions.length===0){
    positions=data.state.players.map(p=>p.pos);
    $('tokens').innerHTML='<div id="token-0" class="token" aria-label="플레이어 1">1</div><div id="token-1" class="token p1" aria-label="플레이어 2">2</div>';
    positions.forEach((p,i)=>placeToken(i,p));return;
  }
  moving=true;renderControls();
  try{
    for(let who=0;who<2;who++){
      const to=destinations ? (destinations[who] ?? positions[who]) : data.state.players[who].pos;
      const distance=(to-positions[who]+32)%32;
      if(!distance)continue;
      const path=FX.simple?[to]:distance<=12?Array.from({length:distance},(_,i)=>(positions[who]+i+1)%32):[to];
      for(let index=0;index<path.length;index++){
        if(localEpoch!==epoch)return;
        const pos=path[index];placeToken(who,pos);positions[who]=pos;
        FX.pulse($('tile-'+pos),who===0?'#71c4ed':'#efb16e');
        if(index%2===0)FX.sound('tick');
        if(!FX.simple)FX.animate($('token-'+who),[{scale:'1'},{scale:'1.2',offset:.4},{scale:'1'}],{duration:125});
        await sleep(FX.simple?70:index===path.length-1?170:100);
      }
      if(localEpoch!==epoch)return;
      const pos=FX.center($('token-'+who));FX.burst(who===0?'#71c4ed':'#efb16e',pos.x,pos.y,16);
      FX.impact(.55,$('board-shell'));FX.sound('hit');
    }
  } finally {moving=false;renderControls();}
}
async function poll(){
  try{
    const response=await fetch('/api/state'); if(!response.ok)throw new Error('연결 오류');
    data=await response.json();
    if(generation!==data.generation||(!data.state&&positions.length)){generation=data.generation;epoch++;activeSkip?.();seen=data.state?.visual_seq||0;eventQueue=[];positions=[];selected=0;auto=false;lastTurn='';scheduleEnd=-1;FX.clear();$('cinematic').hidden=true;$('news').dataset.key='';$('dice').innerHTML=FX.diceFace(1)+FX.diceFace(1);}
    if(data.state){for(const event of data.state.visual_events||[]){if(event.id>seen){eventQueue.push(event);seen=event.id;}}}
    const snapshotKey=JSON.stringify(data);
    if(snapshotKey!==lastSnapshot){lastSnapshot=snapshotKey;render();}
    playEvents();
    if(auto&&data.mode==='solo'&&!busy&&!moving&&!sending&&Date.now()>autoAt){const phase=data.state.phase;autoAt=Date.now()+1200;if(phase==='roll')action('roll');else if(phase==='rent')action(data.state.players[currentPlayer()].passes?'use_pass':'pay_rent');else if(['manage','travel'].includes(phase))action('end');}
  }catch(e){$('status').textContent='Python 연결이 끊겼습니다. 실행 중인 터미널을 확인하세요.';}
}
async function pollLoop(){await poll();setTimeout(pollLoop,220);}

async function playEvent(event,localEpoch){
  const valid=()=>localEpoch===epoch;
  if(event.kind==='dice'){
    $('dice-total').textContent='행운이 굴러갑니다…';$('dice').classList.add('rolling');
    for(let i=0;i<(FX.simple?2:9);i++){
      if(!valid())return;
      $('dice').innerHTML=FX.diceFace(1+Math.floor(Math.random()*6))+FX.diceFace(1+Math.floor(Math.random()*6));
      FX.sound('roll');await sleep(FX.simple?60:45+i*8);
    }
    $('dice').classList.remove('rolling');$('dice').innerHTML=event.dice.map(FX.diceFace).join('');
    const sum=event.dice.reduce((a,b)=>a+b,0),doubles=event.dice[0]===event.dice[1];
    $('dice-total').textContent=(doubles?'더블! · ':'')+'총 '+sum+'칸 이동';
    FX.impact(.7,$('board-shell'));FX.sound('hit');FX.pulse($('dice'),doubles?'good':'neutral');
    await sleep(FX.simple?80:210);if(!valid())return;
    await moveTokens(event.who!=null&&event.to_pos!=null?{[event.who]:event.to_pos}:null);return;
  }
  const city=event.city,hasCity=city!==null&&city!==undefined,effect=event.effect;
  const tile=hasCity?$('tile-'+city):$('dice');
  if(event.kind!=='disaster'){
    const good=['build','buy','salary','card','pass','stock_sell','relief'].includes(effect)||event.amount>0;
    const tone=good?'good':['rent','stock_buy'].includes(effect)||event.amount<0?'bad':'neutral';
    FX.pulse(tile,tone);
    if(effect==='build'){tile?.querySelectorAll('.building').forEach(b=>b.classList.add('rise-building'));FX.sound('build');FX.impact(.7,$('board-shell'));}
    else FX.sound(good?'good':'tick');
    const pos=FX.center(tile);FX.burst(FX.palette[tone],pos.x,pos.y,good?28:12);
    const own=event.who==null||event.who===currentPlayer()||data.mode==='solo';
    const amount=own&&Number.isFinite(event.amount)?' · '+Math.abs(event.amount)+'만원':'';
    FX.floatText(event.title+amount,hasCity?tile:effect==='fund'?$('fund'):document.querySelector('.wallet'),tone);
    if(own&&['salary','rent','stock_buy','stock_sell','relief'].includes(effect))FX.pulse(document.querySelector('.wallet'),tone);
    await sleep(FX.simple?160:430);return;
  }
  const overlay=$('cinematic'),card=$('focus-card'),caption=$('event-caption'),chance=$('probability'),subtitle=$('event-subtitle');
  const info=infoFor(effect),steps=event.steps||[],level=event.before??event.level??(hasCity?data.state.levels[city]:0);
  const water=['flood','tsunami'].includes(effect),destructive=['war','missile','asteroid','earthquake'].includes(effect);
  const color=water?'#81e0f5':destructive?'#ffa077':info.tone==='good'?'#b2edb6':info.tone==='bad'?'#d7b0ef':'#f0d18e';
  let skipped=false,wake=null;
  const previousFocus=document.activeElement;
  activeSkip=()=>{skipped=true;wake?.();};
  const pause=async ms=>{
    if(skipped||!valid())return false;
    await new Promise(resolve=>{let timer;const done=()=>{clearTimeout(timer);wake=null;resolve();};wake=done;timer=setTimeout(done,FX.simple?Math.min(ms,140):ms);});
    return !skipped&&valid();
  };
  overlay.style.setProperty('--accent',color);overlay.className='cinema-'+(water?'water':info.tone);
  overlay.hidden=false;chance.innerHTML='';subtitle.textContent='';
  card.getAnimations().forEach(a=>a.cancel());card.className='';
  card.innerHTML=hasCity?flag(city)+'<h2>'+escapeHTML(data.board[city].name)+'</h2><small>'+(event.global_war?'WORLDWIDE · 세계전쟁':'WORLD EVENT · 현장 중계')+'</small><div class="focus-ground"></div>'+buildings(level):'<div class="global-symbol">✦</div><h2>'+escapeHTML(event.title)+'</h2>';
  caption.innerHTML='<span class="event-kicker">'+(destructive?'BREAKING NEWS':info.tone==='good'?'NEW OPPORTUNITY':'WORLD NEWS')+'</span>'+escapeHTML(event.title);
  subtitle.textContent=event.subtitle||info.description||'';$('skip-effect').focus({preventScroll:true});
  try{
    if(hasCity&&!FX.simple){
      const pos=FX.center(tile);
      FX.animate(card,[{transform:'translate('+(pos.x-innerWidth/2)+'px,'+(pos.y-innerHeight/2)+'px) scale(.18)',opacity:.3},{transform:'translate(0,0) scale(1.035)',opacity:1,offset:.85},{transform:'scale(1)',opacity:1}],{duration:560,easing:'cubic-bezier(.2,.8,.2,1)'});
    }
    FX.animate(caption,[{opacity:0,translate:'0 18px'},{opacity:1,translate:'0 0'}],{duration:400});
    if(!await pause(570))return;
    if(['war','missile'].includes(effect))card.insertAdjacentHTML('beforeend','<div class="target-reticle"></div>');
    if(effect==='asteroid')card.insertAdjacentHTML('beforeend','<div class="meteor"></div>');
    if(destructive&&!await pause(effect==='asteroid'?580:300))return;
    if(destructive){
      card.classList.add('focus-shake');FX.sound('hit');FX.impact(1.8);
      if(effect==='earthquake')card.insertAdjacentHTML('beforeend','<div class="crack"></div>');
      else card.insertAdjacentHTML('beforeend','<div class="shockwave"></div><div class="impact-flash"></div>');
      FX.burst(effect==='earthquake'?'#c7b7a0':'#ffb377',innerWidth/2,innerHeight/2+60,60);
      if(event.global_war)data.board.forEach((t,i)=>{if(t.kind==='city')FX.pulse($('tile-'+i),'bad');});
    }else if(water){
      card.insertAdjacentHTML('beforeend','<div class="water"></div><div class="rain-lines"></div>');FX.sound('water');FX.burst('#9ee9f4',innerWidth/2,innerHeight/2+70,25);
    }else{
      card.insertAdjacentHTML('beforeend','<div class="market-arrow '+(info.tone==='bad'?'down':'')+'">'+(info.tone==='bad'?'↓':'↑')+'</div>');
      card.classList.add('shine');FX.sound(info.tone==='bad'?'bad':'good');FX.burst(color,innerWidth/2,innerHeight/2+40,55);
    }
    if(!await pause(300))return;
    if(event.destroyed_all||effect==='asteroid'){
      card.querySelectorAll('.building').forEach(b=>b.classList.add('falling'));
      chance.innerHTML='<span class="event-summary">'+(level?'건물 전체 붕괴 · 재건 필요':'파괴할 건물 없음')+'</span>';
      if(level){FX.sound('break');FX.impact(2);FX.burst('#ffce9b',innerWidth/2,innerHeight/2+90,55);}
    }
    for(const step of steps){
      const name=['','별장','빌딩','호텔'][step.level];
      card.classList.remove('focus-shake');chance.className='';
      chance.innerHTML='<small>'+name+' 파괴 확률</small><div class="probability-number">'+step.chance+'%</div>';FX.sound('tick');
      if(!await pause(650))return;
      if(step.destroyed){
        card.querySelector('[data-level="'+step.level+'"]')?.classList.add('falling');chance.querySelector('small').textContent=name+' 붕괴!';
        FX.shatter(chance.querySelector('.probability-number'),step.chance+'%');card.insertAdjacentHTML('beforeend','<div class="impact-flash"></div>');
      }else{
        chance.innerHTML='<small>'+name+' · 파괴 판정을 버텼습니다</small><span class="event-summary">DEFENSE · 생존!</span>';
        card.insertAdjacentHTML('beforeend','<div class="survival-ring"></div>');card.classList.add('shine');FX.sound('survive');FX.burst('#c6ffb8');
      }
      if(!await pause(step.destroyed?680:850))return;
    }
    if(!steps.length&&!event.destroyed_all&&['earthquake','war','missile'].includes(effect))chance.innerHTML='<span class="event-summary">건물이 없어 피해 없음</span>';
    if(event.duration)chance.insertAdjacentHTML('beforeend','<div class="event-duration">'+event.duration+'턴 동안 적용</div>');
    if(!await pause(water?1000:800))return;
    card.classList.remove('focus-shake');FX.animate(card,[{opacity:1,scale:'1'},{opacity:0,scale:'.94'}],{duration:220});await pause(230);
  }finally{
    if(localEpoch===epoch){overlay.hidden=true;card.className='';card.getAnimations().forEach(a=>a.cancel());if(previousFocus?.isConnected)previousFocus.focus({preventScroll:true});FX.pulse(tile,info.tone);}
    activeSkip=null;
  }
}
async function playEvents(){
  if(busy||moving||!eventQueue.length)return;
  busy=true;const localEpoch=epoch;renderControls();
  try{while(eventQueue.length&&localEpoch===epoch){await playEvent(eventQueue.shift(),localEpoch);}}
  catch(e){console.error(e);}
  finally{busy=false;$('cinematic').hidden=true;$('dice').classList.remove('rolling');renderControls();if(eventQueue.length)playEvents();else if(localEpoch===epoch)moveTokens();}
}

function openModal(kind,title){modalKind=kind;$('modal-title').textContent=title;$('modal-content').replaceChildren();$('modal').showModal();}
$('close-modal').onclick=()=>$('modal').close();$('modal').onclose=()=>modalKind='';
$('logs').onclick=()=>{openModal('logs','게임 로그');render();};
$('event-guide').onclick=()=>{
  openModal('events','세계 뉴스 · 이벤트 도감');
  $('modal-content').innerHTML='<div class="balance-note">뉴스는 2~7턴마다 방영됩니다. 초반 8턴은 건물 파괴 재난을 쉬어가며, 같은 사건이 연속으로 나오지 않습니다. 통행료 상승은 최대 2배, 통행료 중단 효과는 상승 효과보다 우선합니다.</div><div class="news-guide-grid">'+data.news_types.map(n=>{
    const info=infoFor(n.target),tone=n.amount? n.amount>0?'good':'bad':info.tone;
    return '<section class="news-guide-card"><small class="'+tone+'">'+({good:'↑ 호재',bad:'↓ 악재',neutral:'◇ 세계 소식'})[tone]+'</small><b>'+escapeHTML(n.name)+'</b><p>'+escapeHTML(n.description)+'</p>'+(n.weight?'<small>기본 발생 가중치 '+n.weight+'</small>':'')+'</section>';
  }).join('')+'</div><p class="hint">지진: 호텔 30% → 빌딩 50% → 별장 70%, 한 번 버티면 종료합니다. 지역 전쟁은 전부 파괴하고, 세계전쟁(20%)은 모든 도시에 확률 파괴를 적용합니다. 지진해일은 10~15턴 침수, 소행성은 전부 파괴 후 5~10턴 관광객 증가 효과를 줍니다.</p>';
};
$('stocks').onclick=()=>{openModal('stocks','주식 시장');chartStock=0;renderChart();};
function renderChart(){
  const stocks=data.state.stocks,stock=stocks[chartStock],values=stock.history,min=Math.min(...values),max=Math.max(...values),range=Math.max(10,max-min),bottom=min-range*.15,top=max+range*.15;
  const points=values.map((v,i)=>`${40+i*470/Math.max(1,values.length-1)},${155-(v-bottom)/(top-bottom)*125}`).join(' ');
  $('modal-content').innerHTML=`<select id="chart-choice" aria-label="종목 선택">${stocks.map((s,i)=>`<option value="${i}" ${i===chartStock?'selected':''}>${escapeHTML(s.name)}</option>`).join('')}</select><div class="selection-body" style="margin-top:20px">${flag(stock.city)}<div><strong>${stock.price}만원</strong><small>${data.state.stock_holdings[currentPlayer()][chartStock]}주 보유 · 가격 변화 ${values.length}건</small></div></div><svg class="stock-chart" viewBox="0 0 550 180" role="img" aria-label="${escapeHTML(stock.name)} 가격 그래프"><path d="M40 20V155H520" stroke="#567270" fill="none"/><text x="5" y="30" fill="#91aaa4" font-size="10">${max}</text><text x="5" y="155" fill="#91aaa4" font-size="10">${min}</text>${values.length===1?`<circle cx="40" cy="${155-(values[0]-bottom)/(top-bottom)*125}" r="4" fill="#e9c67a"/>`:`<polyline points="${points}" fill="none" stroke="#e9c67a" stroke-width="3"/>`}</svg><p class="hint">해당 국가의 뉴스에 따라 가격이 변합니다. 매수·매도는 오른쪽 주식 목록에서 할 수 있습니다.</p>`;
  $('chart-choice').onchange=e=>{chartStock=Number(e.target.value);renderChart();};
}
$('cheats').onclick=()=>{
  if(data.mode!=='solo')return;openModal('cheats','테스트 치트 메뉴');
  $('modal-content').innerHTML=`<div class="cheat-grid"><label>플레이어<select id="cheat-player"><option value="0">P1</option><option value="1">P2</option></select></label><label>이동할 위치<select id="cheat-city">${data.board.map((t,i)=>`<option value="${i}">${i}. ${escapeHTML(t.name)}</option>`).join('')}</select></label></div><button id="cheat-move">선택 위치로 이동</button><button id="cheat-items">통행권 + 미사일 발사권 지급</button><div class="cheat-section"><label>즉시 방영할 뉴스<select id="cheat-news"><option value="">랜덤 뉴스</option>${data.news_types.map(n=>`<option value="${n.target}">${escapeHTML(n.name)}</option>`).join('')}</select></label><button id="cheat-publish">뉴스 즉시 방영</button></div><div class="cheat-section"><label class="auto-label"><input id="auto-play" type="checkbox" ${auto?'checked':''}>자동 주사위 · 턴 넘기기</label><p class="hint">P1과 P2를 번갈아 진행합니다. 연출과 이동이 끝나면 다음 행동을 합니다.</p></div>`;
  $('cheat-player').value=String(data.state.turn);$('cheat-city').value=String(selected);
  const cheat=async(kind,extra={})=>{try{await api('/api/cheat',{kind,player:Number($('cheat-player').value),...extra});await poll();}catch(e){toast(e.message);}};
  $('cheat-move').onclick=()=>cheat('move',{city:Number($('cheat-city').value)});
  $('cheat-items').onclick=()=>cheat('items');$('cheat-publish').onclick=()=>{const target=$('cheat-news').value||null;$('modal').close();cheat('news',{target});};$('auto-play').onchange=e=>auto=e.target.checked;
};
if(location.protocol==='file:'){
  $('status').textContent='Python 서버가 필요합니다';
  $('lobby-error').textContent='화면 파일을 직접 열었습니다. 이 폴더의 “블루마블 실행.bat”을 실행해 주세요.';
  ['solo','host','join'].forEach(id=>$(id).disabled=true);
}else pollLoop();
