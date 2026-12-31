// Sintetizador: cada función crea una nota en cualquier contexto de audio (en vivo o para exportar)
const SONIDOS = {piano:'Piano',epiano:'Piano eléctrico',organo:'Órgano',cuerdas:'Cuerdas',lead:'Sinte',chip:'8 bits'};
const MANDOS = {volumen:['Volumen',.8],brillo:['Brillo',.5],ataque:['Ataque',0],soltado:['Duración al soltar',.25],eco:['Eco de sala',.2]};
const sinte = {sonido:'piano',sostenido:false,...Object.fromEntries(Object.entries(MANDOS).map(([k,v])=>[k,v[1]]))};
const frec = m => 440*2**((m-69)/12);
const _ondas = new WeakMap();
function onda(ctx,n,arm){let o=_ondas.get(ctx);if(!o)_ondas.set(ctx,o={});
  return o[n]??=ctx.createPeriodicWave(new Float32Array(arm.length+1),new Float32Array([0,...arm]));}
function tocarNota(ctx,salida,m,t,p=sinte){
  const f=frec(m),amp=ctx.createGain(),rel=ctx.createGain(),filtro=ctx.createBiquadFilter(),osc=[];
  const s=p.sonido,br=2**((p.brillo-.5)*4),at=.003+p.ataque*.6,g=amp.gain,tope=v=>Math.min(18000,Math.max(80,v));
  filtro.type='lowpass';filtro.Q.value=.4;
  const mk=(tipo,fr,gan=1,det=0,dest=filtro)=>{const o=ctx.createOscillator(),k=ctx.createGain();
    if(typeof tipo==='string')o.type=tipo;else o.setPeriodicWave(tipo);
    o.frequency.value=fr;o.detune.value=det;k.gain.value=gan;o.connect(k).connect(dest);o.start(t);osc.push(o);return [o,k];};
  g.setValueAtTime(0,t);
  const decae=(pico,tau)=>{g.linearRampToValueAtTime(pico,t+at);g.setTargetAtTime(0,t+at,tau);};
  const fijo=(pico,a=0)=>g.linearRampToValueAtTime(pico,t+at+a);
  if(s==='piano'){
    const w=onda(ctx,'piano',[1,.55,.32,.24,.13,.1,.06,.05,.03,.02]);mk(w,f,.55,-2);mk(w,f*1.0006,.45,2);
    filtro.frequency.setValueAtTime(tope((f*7+900)*br),t);filtro.frequency.setTargetAtTime(tope((f*2.2+250)*br),t,.35);
    decae(.42,Math.max(.25,2.6*2**((48-m)/20)));
  }else if(s==='epiano'){
    mk('sine',f,.8);const [port]=mk('sine',f,.3);
    const mod=(r,ind,tau)=>{const o=ctx.createOscillator(),k=ctx.createGain();o.frequency.value=f*r;k.gain.setValueAtTime(f*ind*br,t);k.gain.setTargetAtTime(0,t,tau);o.connect(k).connect(port.frequency);o.start(t);osc.push(o);};
    mod(1,1.6,.7);mod(Math.min(14,9000/f),1.1,.08);filtro.frequency.value=9000;decae(.42,Math.max(.3,1.6*2**((60-m)/24)));
  }else if(s==='organo'){mk(onda(ctx,'org',[1,.7,.5,.45,0,.2,0,.25]),f,.8);mk('sine',f/2,.35);filtro.frequency.value=tope(5000*br);fijo(.2);
  }else if(s==='cuerdas'){mk('sawtooth',f,.33,-9);mk('sawtooth',f,.33,0);mk('sawtooth',f,.33,8);filtro.frequency.value=tope((1400+f)*br);fijo(.22,.16);
  }else if(s==='lead'){mk('sawtooth',f,.6);mk('square',f,.3,6);filtro.Q.value=5;filtro.frequency.setValueAtTime(tope(f*8*br),t);filtro.frequency.setTargetAtTime(tope(f*3*br),t,.18);fijo(.17);
  }else{mk('square',f,.6);filtro.frequency.value=tope(14000*br);fijo(.16);}
  filtro.connect(amp).connect(rel).connect(salida);
  let fin=false;
  return {parar(t2){if(fin)return;fin=true;const r=(.03+p.soltado*1.6);
    rel.gain.setValueAtTime(1,Math.max(t2,t+.02));rel.gain.setTargetAtTime(0,Math.max(t2,t+.02),r/4);osc.forEach(o=>o.stop(Math.max(t2,t+.02)+r*2));osc[0].onended=()=>rel.disconnect();}};
}
function cadena(ctx,p=sinte){
  const ent=ctx.createGain(),vol=ctx.createGain(),eco=ctx.createGain(),conv=ctx.createConvolver(),lim=ctx.createDynamicsCompressor();
  const n=ctx.sampleRate*1.8|0,b=ctx.createBuffer(2,n,ctx.sampleRate);
  for(let c=0;c<2;c++){const d=b.getChannelData(c);for(let i=0;i<n;i++)d[i]=(Math.random()*2-1)*(1-i/n)**3;}
  conv.buffer=b;lim.threshold.value=-10;lim.ratio.value=8;
  ent.connect(vol);ent.connect(conv).connect(eco).connect(vol);vol.connect(lim).connect(ctx.destination);
  const ajustar=()=>{vol.gain.value=p.volumen**2*1.6;eco.gain.value=p.eco*.7;};ajustar();
  return {ent,ajustar};
}
async function grabacionAWav(notas,p){
  const dur=Math.max(...notas.map(n=>n.b))+3,ctx=new OfflineAudioContext(2,dur*44100|0,44100),c=cadena(ctx,p);
  for(const n of notas)tocarNota(ctx,c.ent,n.m,n.a+.05,p).parar(n.b+.05);
  const b=await ctx.startRendering(),L=b.getChannelData(0),R=b.getChannelData(1),v=new DataView(new ArrayBuffer(44+L.length*4));
  const txt=(o,s)=>[...s].forEach((c,i)=>v.setUint8(o+i,c.charCodeAt(0)));
  txt(0,'RIFF');v.setUint32(4,36+L.length*4,true);txt(8,'WAVEfmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,2,true);
  v.setUint32(24,44100,true);v.setUint32(28,176400,true);v.setUint16(32,4,true);v.setUint16(34,16,true);txt(36,'data');v.setUint32(40,L.length*4,true);
  for(let i=0;i<L.length;i++){v.setInt16(44+i*4,Math.max(-1,Math.min(1,L[i]))*32767,true);v.setInt16(46+i*4,Math.max(-1,Math.min(1,R[i]))*32767,true);}
  return new Blob([v],{type:'audio/wav'});
}
