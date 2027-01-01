// Instrumentos: muestras grabadas de notas reales, corregidas para que suenen en La = 440, y dos sintetizadores.
const SONIDOS={piano:'Piano de cola',epiano:'Piano eléctrico',organo:'Órgano',cuerdas:'Cuerdas',guitarra:'Guitarra acústica',electrica:'Guitarra eléctrica',bajo:'Bajo',flauta:'Flauta',marimba:'Marimba',lead:'Sinte',chip:'8 bits'};
const MANDOS={volumen:['Volumen',.8],brillo:['Brillo',.6],ataque:['Ataque',0],soltado:['Duración al soltar',.25],eco:['Eco de sala',.15]};
const sinte={sonido:'piano',sostenido:false,...Object.fromEntries(Object.entries(MANDOS).map(([k,v])=>[k,v[1]]))};
const frec=m=>440*2**((m-69)/12),NIVEL={piano:.62,epiano:.5,organo:.3,cuerdas:.38,guitarra:.55,electrica:.42,bajo:.62,flauta:.4,marimba:.6};
const muestras={},_carga={};let _afina;
// Descarga y prepara las notas grabadas de un instrumento (solo la primera vez)
const cargarSonido=(ctx,n)=>!NIVEL[n]?Promise.resolve():_carga[n]??=(async()=>{_afina??=fetch('/web/muestras/afinacion.json').then(r=>r.json());const a=(await _afina)[n];
  muestras[n]=(await Promise.all(Object.entries(a).map(async([m,c])=>({m:+m,c,b:await ctx.decodeAudioData(await(await fetch(`/web/muestras/${n}/${m}.mp3`)).arrayBuffer())})))).sort((x,y)=>x.m-y.m);})().catch(e=>{delete _carga[n];throw e;});
// afinar: semitonos, para igualar la afinación de una grabación. fuerza: de 0 a 1
function tocarNota(ctx,salida,m,t,p=sinte,fuerza=.8,afinar=0){
  const s=p.sonido,f=frec(m+afinar),amp=ctx.createGain(),rel=ctx.createGain(),filtro=ctx.createBiquadFilter(),br=2**((p.brillo-.5)*4),at=.002+p.ataque*.6,tope=v=>Math.min(20000,Math.max(80,v));
  filtro.type='lowpass';filtro.Q.value=.3;const fu=[],g=amp.gain,l=muestras[s];g.setValueAtTime(0,t);
  if(l){const x=l.reduce((a,b)=>Math.abs(b.m-m)<Math.abs(a.m-m)?b:a),o=ctx.createBufferSource();o.buffer=x.b;
    // en los extremos del piano se respeta parte del estiramiento natural
    o.playbackRate.value=2**((m+afinar-x.m-x.c/100*(Math.abs(x.m-66)>32?.6:1))/12);
    filtro.frequency.value=tope((2200+f*9)*br*(.45+fuerza*.7));o.connect(filtro);o.start(t);fu.push(o);g.linearRampToValueAtTime(NIVEL[s]*(.25+.75*fuerza)*(.35+.65*fuerza),t+at);
  }else{const mk=(tipo,fr,k,det=0)=>{const o=ctx.createOscillator(),q=ctx.createGain();o.type=tipo;o.frequency.value=fr;o.detune.value=det;q.gain.value=k;o.connect(q).connect(filtro);o.start(t);fu.push(o);};
    if(s==='chip'){mk('square',f,.6);filtro.frequency.value=tope(14000*br);g.linearRampToValueAtTime(.15*fuerza,t+at);}
    else if(s==='lead'){mk('sawtooth',f,.55,-4);mk('sawtooth',f,.35,4);filtro.Q.value=3;filtro.frequency.setValueAtTime(tope(f*8*br),t);filtro.frequency.setTargetAtTime(tope(f*3.5*br),t,.2);g.linearRampToValueAtTime(.19*fuerza,t+at);}
    else{mk('triangle',f,.8);mk('sine',2*f,.15);filtro.frequency.value=6000;g.linearRampToValueAtTime(.4*fuerza,t+at);g.setTargetAtTime(0,t+at,.6);}}  // mientras carga el instrumento
  filtro.connect(amp).connect(rel).connect(salida);let fin=false;
  return {parar(t2){if(fin)return;fin=true;const r=.05+p.soltado*1.5,x=Math.max(t2,t+.02);rel.gain.setValueAtTime(1,x);rel.gain.setTargetAtTime(0,x,r/4);fu.forEach(o=>o.stop(x+r*2));fu[0].onended=()=>rel.disconnect();}};
}
// Limitador: evita que la suma de pistas e instrumentos sature
function limitador(ctx){const e=ctx.createGain(),c=ctx.createDynamicsCompressor();e.gain.value=.84;c.threshold.value=-4;c.knee.value=3;c.ratio.value=20;c.attack.value=.002;c.release.value=.18;e.connect(c).connect(ctx.destination);return e;}
function cadena(ctx,p=sinte,destino=limitador(ctx)){
  const ent=ctx.createGain(),vol=ctx.createGain(),eco=ctx.createGain(),conv=ctx.createConvolver(),n=ctx.sampleRate*1.8|0,b=ctx.createBuffer(2,n,ctx.sampleRate);
  for(let c=0;c<2;c++){const d=b.getChannelData(c);let y=0;for(let i=0;i<n;i++){y+=.45*((Math.random()*2-1)-y);d[i]=y*(1-i/n)**3.2;}}
  conv.buffer=b;ent.connect(vol);ent.connect(conv).connect(eco).connect(vol);vol.connect(destino);
  const ajustar=()=>{vol.gain.value=p.volumen**2*1.5;eco.gain.value=p.eco*.8;};ajustar();return {ent,ajustar};
}
async function grabacionAWav(notas,p){
  const dur=Math.max(...notas.map(n=>n.b))+3,ctx=new OfflineAudioContext(2,dur*44100|0,44100);await cargarSonido(ctx,p.sonido);const c=cadena(ctx,p);
  for(const n of notas)tocarNota(ctx,c.ent,n.m,n.a+.05,p,n.f??.8).parar(n.b+.05);
  const b=await ctx.startRendering(),L=b.getChannelData(0),R=b.getChannelData(1),v=new DataView(new ArrayBuffer(44+L.length*4));
  const txt=(o,s)=>[...s].forEach((c,i)=>v.setUint8(o+i,c.charCodeAt(0)));
  txt(0,'RIFF');v.setUint32(4,36+L.length*4,true);txt(8,'WAVEfmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,2,true);
  v.setUint32(24,44100,true);v.setUint32(28,176400,true);v.setUint16(32,4,true);v.setUint16(34,16,true);txt(36,'data');v.setUint32(40,L.length*4,true);
  for(let i=0;i<L.length;i++){v.setInt16(44+i*4,Math.max(-1,Math.min(1,L[i]))*32767,true);v.setInt16(46+i*4,Math.max(-1,Math.min(1,R[i]))*32767,true);}
  return new Blob([v],{type:'audio/wav'});
}
