const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const PISTA={vocals:['Voz','#c8431a'],drums:['Batería','#3b5b8c'],bass:['Bajo','#6a4a86'],guitar:['Guitarra','#b07a10'],piano:['Piano','#23766b'],strings:['Cuerdas','#a0456b'],synth:['Sintes','#3d7f9c'],wind:['Viento','#7b7a2c'],other:['Resto','#66706a'],original:['Canción','#66706a']};
const ORDEN=Object.keys(PISTA),reloj=s=>`${Math.max(0,s)/60|0}:${String(Math.max(0,s)%60|0).padStart(2,'0')}`;
let ctx,bus,sal,canciones=[],cancion=null,P=null,vista='mezcla',buf={},mezcla={},carga=0;

// ---------- utilidades ----------
let avisoT;function aviso(t,mal,abrir){const a=$('#aviso');a.querySelector('span').textContent=t;a.querySelector('button').hidden=!abrir;a.className=mal?'mal':'';a.hidden=false;clearTimeout(avisoT);avisoT=setTimeout(()=>a.hidden=true,mal||abrir?9000:4000);}
async function api(url,op){let r;try{r=await fetch(url,op);}catch{throw Error(T('La app no responde. Ciérrala y vuelve a abrirla.'));}
  if(!r.ok){let e='Algo ha fallado.';try{e=(await r.json()).error||e;}catch{}throw Error(deServidor(e));}return r;}
const json=(url,datos,method='POST')=>api(url,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(datos)});
const intenta=f=>async(...a)=>{try{return await f(...a);}catch(e){console.error(e);progreso(null);aviso(e.message,true);}};
function progreso(t,p){const z=$('#progreso');z.hidden=t==null;if(t==null)return;$('#progreso-texto').textContent=t;const b=z.querySelector('progress');if(p==null)b.removeAttribute('value');else b.value=p;$('#progreso-num').textContent=p==null?'':Math.round(p*100)+' %';}
let ocupada=false;
async function trabajo(url,datos){
  if(ocupada)throw Error(T('Espera a que termine lo que está en marcha.'));ocupada=true;
  try{const {trabajo:id}=await(await json(url,datos)).json();
    for(;;){const t=await(await api('/api/trabajos/'+id)).json();progreso(deServidor(t.mensaje)+(t.quedan?' · '+T('quedan unos {0}',t.quedan<90?Math.ceil(t.quedan/10)*10+' s':Math.ceil(t.quedan/60)+' min'):''),t.progreso||null);
      if(t.estado==='hecho')return t.resultado;if(t.estado==='error')throw Error(deServidor(t.error));await new Promise(r=>setTimeout(r,400));}
  }finally{ocupada=false;progreso(null);}
}
const guardado=n=>aviso(T('Guardado en Descargas, carpeta Estudio Musical: {0}',n),false,true);
const abrirCarpeta=intenta(()=>api('/api/abrir-carpeta',{method:'POST'}));$('#aviso button').onclick=abrirCarpeta;
const bajar=intenta(async(blob,nombre)=>guardado((await(await api('/api/guardar?nombre='+encodeURIComponent(nombre),{method:'POST',body:blob,headers:{'Content-Type':'application/octet-stream'}})).json()).archivo));
function audio(){if(!ctx){ctx=new AudioContext({latencyHint:'interactive'});bus=limitador(ctx);sal=cadena(ctx,sinte,bus);pedirSonido();}if(ctx.state==='suspended')ctx.resume();return ctx;}
const pedirSonido=()=>cargarSonido(ctx,sinte.sonido).catch(()=>aviso(T('No he podido cargar ese instrumento.'),true));

// ---------- canciones ----------
async function listar(){canciones=await(await api('/api/canciones')).json();pintarLista();}
function pintarLista(){$('#lista').replaceChildren(...canciones.map(c=>{const li=document.createElement('li');li.className=c.id===cancion?.id?'sel':'';
  const b=document.createElement('button');b.className='abrir';const s=document.createElement('span'),m=document.createElement('small');s.textContent=c.titulo;b.title=c.titulo;
  m.textContent=reloj(c.duracion)+(c.pistas.length?' · '+T('{0} pistas',c.pistas.length):'')+(c.partitura?' · '+T('partitura'):'');b.append(s,m);b.onclick=intenta(()=>abrir(c));
  const x=document.createElement('button');x.className='quitar';x.textContent='✕';x.setAttribute('aria-label',T('Borrar {0}',c.titulo));
  x.onclick=intenta(async()=>{if(!confirm(T('¿Borrar «{0}» de la app, con sus pistas y su partitura?\nTu archivo original no se toca.',c.titulo)))return;
    if(c.id===cancion?.id){parar();clearTimeout(guardaT);cancion=null;P=null;buf={};mostrar();}await api('/api/canciones/'+c.id,{method:'DELETE'});await listar();});
  li.append(b,x);return li;}));}
const importar=intenta(async archivos=>{let c;for(const f of archivos){progreso(T('Importando {0}',f.name));
    c=await(await api('/api/canciones?nombre='+encodeURIComponent(f.name),{method:'POST',body:f,headers:{'Content-Type':'application/octet-stream'}})).json();}
  progreso(null);await listar();if(c){ir('mezcla');await abrir(c);}});
async function guardarYa(){if(!guardaT)return;clearTimeout(guardaT);guardaT=0;await guardar();}
async function abrir(c){
  parar();await guardarYa();cancion=c;P=null;pos=0;const n=++carga;pintarLista();buf={};mostrar();
  const part=await(await api(`/api/canciones/${c.id}/partitura`)).json();if(n!==carga)return;
  if(part){P=part;nuevaPartitura();}else mostrar();
  await cargarPistas(n);
}
async function cargarPistas(n){
  audio();const ps=cancion.pistas.length?ORDEN.filter(p=>cancion.pistas.includes(p)):['original'],c=cancion;
  mezcla=Object.fromEntries(ps.map(p=>[p,{vol:1,mudo:false,solo:false}]));const nuevo={};progreso(T('Cargando el audio'));
  for(const p of ps){const b=await(await api(`/api/canciones/${c.id}/audio/${p}?v=${ps.length}`)).arrayBuffer();const d=await ctx.decodeAudioData(b);if(n!==carga)return;nuevo[p]=d;}
  buf=nuevo;progreso(null);mostrar();
}
function mostrar(){
  const hay=!!cancion;$('#sin-cancion').hidden=hay;$('#con-cancion').hidden=!hay;
  $('#sacar').hidden=!hay;$('#sin-part').hidden=!!P;$('#con-part').hidden=!P;$('#pr-vacio').hidden=!!P;$('#caida').hidden=!P;
  if(hay){$('#titulo').textContent=cancion.titulo;const sep=cancion.pistas.length>0;$('#atajos').hidden=!sep;$('#exp-sueltas').hidden=!sep;
    $('#separar').textContent=T(sep?'Volver a separar':'Separar pistas');$('#separar').className=sep?'':'principal';
    const ps=sep?['auto',...ORDEN.filter(p=>cancion.pistas.includes(p)&&p!=='drums')]:['auto'],s=$('#mel-pista'),v=s.value;
    s.replaceChildren(...ps.map(p=>new Option(p==='auto'?T('Automática'):T(PISTA[p][0]),p)));if(ps.includes(v))s.value=v;$('#sacar').classList.toggle('sin',!sep);$('#mel-ir').disabled=!sep;
    $('#mel-aviso').textContent=T(sep?'Usa todas las pistas. Para rehacer solo una parte, rellena «desde» y «hasta».':'Primero separa las pistas: la partitura se hace con todas ellas.');}
  carriles();botones();
}
function botones(){$('#play').disabled=vista==='practica'?!P:!modoPart()&&!Object.keys(buf).length;for(const b of $$('#mover>*'))b.disabled=$('#play').disabled;tiempoTexto();}

// ---------- mezclador ----------
const duracion=()=>Math.max(0,...Object.values(buf).map(b=>b.duration));
const ganancia=p=>{const s=Object.values(mezcla).some(x=>x.solo),x=mezcla[p];return x.mudo||(s&&!x.solo)?0:x.vol;};
const picos=new WeakMap();
function picosDe(b){let r=picos.get(b);if(r)return r;const n=1200,a=b.getChannelData(0),k=a.length/n;r=new Float32Array(n);
  for(let i=0;i<n;i++){let m=0;for(let j=i*k|0,e=(i+1)*k;j<e;j+=7){const v=Math.abs(a[j]);if(v>m)m=v;}r[i]=m;}picos.set(b,r);return r;}
function carriles(){
  $('#carriles').replaceChildren(...Object.keys(buf).map(p=>{const nom=T(PISTA[p][0]),col=PISTA[p][1],d=document.createElement('div');d.className='carril';d.dataset.p=p;d.style.setProperty('--c',col);
    d.innerHTML=`<b>${nom}</b><button class="m" aria-label="${T('Silenciar {0}',nom)}" title="${T('Silenciar')}">M</button><button class="s" aria-label="${T('Oír solo {0}',nom)}" title="${T('Solo')}">S</button><input type="range" min="0" max="1.5" step=".01" value="${mezcla[p].vol}" aria-label="${T('Volumen de {0}',nom)}"><canvas></canvas>`;
    d.querySelector('.m').onclick=()=>{mezcla[p].mudo=!mezcla[p].mudo;refrescar();};d.querySelector('.s').onclick=()=>{mezcla[p].solo=!mezcla[p].solo;refrescar();};
    d.querySelector('input').oninput=e=>{mezcla[p].vol=+e.target.value;refrescar();};
    d.querySelector('canvas').onclick=e=>{const r=e.target.getBoundingClientRect();saltar((e.clientX-r.left)/r.width*duracion());};return d;}));refrescar();}
function refrescar(){for(const d of $$('.carril')){const p=d.dataset.p,x=mezcla[p],g=ganancia(p);d.classList.toggle('mudo',!g);
  for(const [q,k] of [['.m','mudo'],['.s','solo']]){const b=d.querySelector(q);b.classList.toggle('activo',x[k]);b.setAttribute('aria-pressed',x[k]);}
  if(son?.gan?.[p])son.gan[p].gain.setTargetAtTime(g,ctx.currentTime,.015);}ondas();}
function ondas(){if(vista!=='mezcla')return;const f=duracion()?posCancion()/duracion():0;for(const d of $$('.carril')){const c=d.querySelector('canvas'),k=devicePixelRatio,w=c.clientWidth*k|0,h=c.clientHeight*k|0;if(!w)continue;
  if(c.width!==w||c.height!==h){c.width=w;c.height=h;}const g=c.getContext('2d'),q=picosDe(buf[d.dataset.p]);g.clearRect(0,0,w,h);
  for(let x=0;x<w;x+=3){const v=q[x/w*q.length|0]*h*.96;g.fillStyle=x/w<f?PISTA[d.dataset.p][1]:'#737b72';g.fillRect(x,(h-v)/2,2,Math.max(1,v));}
  g.fillStyle='#1f2422';g.fillRect(f*w,0,2*k,h);}}
$('#atajos').onclick=e=>{const q=e.target.dataset.dejar;if(!q)return;const l=q.replace('-','').split(',');
  for(const p in mezcla)Object.assign(mezcla[p],{solo:false,vol:1,mudo:q==='todo'?false:q[0]==='-'?l.includes(p):!l.includes(p)});carriles();};
$('#separar').onclick=intenta(async()=>{parar();const c=cancion;const f=await trabajo(`/api/canciones/${c.id}/separar`,{modo:$('#modo').value});await listar();
  if(cancion?.id===c.id){cancion=f;const n=++carga;await cargarPistas(n);}aviso(T('Pistas separadas.'));});
const exportar=sueltas=>intenta(async()=>{const c=cancion,f=$('#formato').value;progreso(T('Exportando'));
  const r=await json(`/api/canciones/${c.id}/exportar`,{formato:f,sueltas,ganancias:Object.fromEntries(Object.keys(mezcla).map(p=>[p,sueltas?1:ganancia(p)]))});
  progreso(null);guardado((await r.json()).archivo);});
$('#exp-mezcla').onclick=exportar(false);$('#exp-sueltas').onclick=exportar(true);

// ---------- reproducción ----------
let son=null,ej=null,pos=0,uPos=0; // pos: segundos de la canción; uPos: semicorcheas de la partitura
const modoPart=()=>P&&(vista==='practica'||vista==='partitura'&&!$('#p-con').checked);
const segU=()=>60/bpmDe(P)/4/($('#p-vel').value/100),finPart=()=>P?.notas.length?Math.max(...P.notas.map(n=>n.s+n.d)):0;
const posCancion=()=>son&&!son.part?Math.min(duracion(),son.p0+Math.max(0,ctx.currentTime-son.t0)):pos;
const posUnidad=()=>!P?0:ej?ej.u:son?.part?son.u0+Math.max(0,ctx.currentTime-son.t0)/son.seg:modoPart()?uPos:P.pulsos&&cancion?unidadDe(P,posCancion()):uPos;
// Partitura, Practicar y Pistas comparten el punto: al mover uno de los dos contadores se mueve el otro.
// La partitura de una grabación propia va aparte, porque no es de la canción abierta.
const enlazada=()=>!!(P?.pulsos&&cancion&&!P.grabada),entre=(a,x,b)=>Math.max(a,Math.min(b,x));
function ponerU(u){uPos=u;if(enlazada())pos=u>0?entre(0,tiempoDe(P,u),cancion.duracion):0;}
function ponerS(t){pos=entre(0,t,cancion?.duracion??0);if(enlazada())uPos=pos>0?entre(0,unidadDe(P,pos),finPart()):0;}
const fuerzaDe=n=>vozDe(n)?vozDe(n)===2?.58:.5:.85;  // la melodía por delante
function reproducir(){
  audio();parar();const t0=ctx.currentTime+.08,part=modoPart();
  if(part){if(uPos>=finPart()-.01)uPos=0;const seg=segU(),tr=transporte(P);son={part,t0,u0:uPos,seg,i:0,voces:[],
      cola:P.notas.filter(n=>n.s+n.d>uPos+.5).map(n=>({a:t0+Math.max(0,n.s-uPos)*seg,b:t0+(n.s+n.d-uPos)*seg-.02,m:n.m+tr,f:fuerzaDe(n)}))};}
  else{if(pos>=duracion()-.05)pos=0;son={part,t0,p0:pos,gan:{},fu:[],i:0,voces:[],cola:[]};
    for(const p in buf){const f=ctx.createBufferSource(),g=ctx.createGain();f.buffer=buf[p];g.gain.value=ganancia(p);f.connect(g).connect(bus);f.start(t0,pos);son.gan[p]=g;son.fu.push(f);}
    if(vista==='partitura'&&P){son.afinar=P.afinacion||0;son.cola=P.notas.map(n=>({a:tiempoDe(P,n.s)-pos+t0,b:tiempoDe(P,n.s+n.d)-pos+t0-.02,m:n.m+transporte(P),f:fuerzaDe(n)})).filter(n=>n.b>t0+.05).map(n=>({...n,a:Math.max(t0,n.a)}));}}
  $('#play').className='redondo sonando';$('#play').setAttribute('aria-label',T('Parar'));programar();son.reloj=setInterval(programar,50);
}
function programar(){const s=son;if(!s)return;while(s.i<s.cola.length&&s.cola[s.i].a<ctx.currentTime+.25){const n=s.cola[s.i++],v=tocarNota(ctx,sal.ent,n.m,Math.max(n.a,ctx.currentTime),sinte,n.f,s.afinar);v.parar(n.b);s.voces.push(n);}
  if(s.part?posUnidad()>=finPart():posCancion()>=duracion()-.02){parar();if(s.part)ponerU(0);else ponerS(0);cuadro();}}
function parar(){if(ej)practicar(false);if(!son)return;if(son.part)ponerU(posUnidad());else ponerS(posCancion());clearInterval(son.reloj);
  if(son.fu)son.fu.forEach(f=>{try{f.stop();}catch{}});
  // corta también las notas ya programadas
  const v=sal;v.ent.gain.setTargetAtTime(0,ctx.currentTime,.03);setTimeout(()=>v.ent.disconnect(),2500);sal=cadena(ctx,sinte,bus);
  son=null;$('#play').className='redondo';$('#play').setAttribute('aria-label',T('Reproducir'));encender([]);}
// Adelantar y retroceder. Mientras se arrastra la barra o se mantiene una flecha no suena nada; al soltar, sigue lo que sonaba.
let antes=null,salta=false;
const total=()=>modoPart()?finPart():duracion(),ahora=()=>modoPart()?posUnidad():posCancion(),salto=s=>ahora()+s/(modoPart()?segU():1);
const sonaba=()=>son||ej?{es:ej?.es}:null;
function colocar(t){parar();if(modoPart())ponerU(entre(0,t,finPart()));else ponerS(t);salta=true;cuadro();salta=false;}
function seguir(a){if(!a)return;if(a.es){if(P.notas.some(n=>a.es(n)&&n.s>=uPos-.01))practicar(true);}else if(ahora()<total()-.05)reproducir();}
function saltar(t){const a=sonaba();colocar(t);seguir(a);}
function mueve(t){antes??=sonaba();colocar(t);}
function suelta(){const a=antes;antes=null;seguir(a);}
$('#atras').onclick=()=>saltar(salto(-5));$('#adelante').onclick=()=>saltar(salto(5));
{const b=$('#barra');b.oninput=()=>mueve(+b.value);b.onchange=b.onpointerup=b.onpointercancel=suelta;}
$('#play').onclick=()=>vista==='practica'&&$('#pr-espera').checked?practicar(!ej):son?(parar(),cuadro()):reproducir();
function tiempoTexto(){const part=modoPart();$('#tiempo').textContent=part?`${reloj(posUnidad()*segU())} / ${reloj(finPart()*segU())}`:`${reloj(posCancion())} / ${reloj(duracion())}`;
  const b=$('#barra');b.max=total()||1;b.value=ahora();b.setAttribute('aria-valuetext',$('#tiempo').textContent);}
function cuadro(){tiempoTexto();ondas();if(vista==='partitura'&&P){rollo();moverCursor();}if(vista==='practica')caida();
  if(son){const t=ctx.currentTime;encender(son.voces.filter(n=>n.a<=t&&n.b>t).map(n=>n.m));}}
(function bucle(){if(son||ej)cuadro();requestAnimationFrame(bucle);})();

// ---------- partitura ----------
let osmd,pintaT,guardaT=0,pasado=[],sel=-1;
const guardar=async()=>{if(!P||!cancion||P.grabada)return;const {_b,...d}=P;const c=cancion;await json(`/api/canciones/${c.id}/partitura`,d,'PUT');c.partitura=true;pintarLista();};
function cambio(ver){if(enlazada())ponerS(pos);clearTimeout(guardaT);guardaT=setTimeout(intenta(()=>{guardaT=0;return guardar();}),300);clearTimeout(pintaT);pintaT=setTimeout(()=>pintar(ver),160);opciones();rollo();}
function nuevaPartitura(){pasado=[];sel=-1;ponerU(0);mostrar();opciones();pintar();const m=P.notas[0];if(m)requestAnimationFrame(()=>{$('#rollo').scrollLeft=0;rollo();});}
function opciones(){if(!P)return;$('#o-facil').checked=P.facil;$('#o-ritmo').checked=P.sencillo;$('#o-nombres').checked=P.nombres;$('#o-compas').value=P.compas;$('#o-bpm').textContent=bpmDe(P);
  $('#o-ritmo').disabled=$('#o-mitad').disabled=$('#o-doble').disabled=!P.crudas&&!P.base;$('#o-cifra').checked=!!P.cifrado;$('#o-cifra-l').hidden=!P.acordes;
  $('#estilos').hidden=!P.base;$$('#estilos button').forEach(b=>{const a=b.dataset.e===P.estilo;b.classList.toggle('activo',a);b.setAttribute('aria-pressed',a);});$('#ed-voz-l').hidden=!dosManos(P);$('#pr-mano-l').hidden=!dosManos(P);$('#o-mitad').disabled||=P.factor<=.5;$('#o-doble').disabled||=P.factor>=2;
  $('#ed-deshacer').disabled=!pasado.length;$('#ed-borrar').disabled=sel<0;
  const tr=transporte(P),k=mod(tr,12),otra=k!==0;$('#p-con').disabled=otra||P.grabada;if($('#p-con').disabled)$('#p-con').checked=false;$('#p-vel').disabled=$('#p-con').checked;
  $('#tono').textContent=(P.grabada?T('Sale de tu grabación. No se guarda sola: expórtala antes de abrir otra canción.')+' ':'')+T('Está en {0}.',nombreTono(P,tr))+(otra?' '+T('La canción original está en {0}, así que no encaja si tocas encima de ella.',nombreTono(P,0)):'');botones();}
async function pintar(ver){
  if(!P||vista!=='partitura')return;osmd??=new opensheetmusicdisplay.OpenSheetMusicDisplay('osmd',{backend:'svg',autoResize:false,drawTitle:false,drawPartNames:false,autoBeam:true,followCursor:false});
  try{await osmd.load(aMusicXML(P,true));osmd.zoom=.85;osmd.render();osmd.cursor.show();moverCursor(true,ver);}catch(e){console.error(e);aviso(T('No he podido dibujar la partitura.'),true);}
}
let cursorU=0;
function moverCursor(reset,ver=salta){const c=osmd?.cursor;if(!c?.iterator)return;const u=Math.max(0,posUnidad())+.01,it=()=>c.iterator.currentTimeStamp.RealValue*16;
  if(reset||u<cursorU){c.reset();}let paso=false;
  for(let k=0;k<9999&&!c.iterator.EndReached;k++){const v=c.iterator.clone();v.moveToNext();if(v.EndReached||v.currentTimeStamp.RealValue*16>u)break;c.next();paso=true;}
  cursorU=it();if(paso&&son||ver){const e=c.cursorElement,p=$('#papel'),y=e.offsetTop;if(y<p.scrollTop||y+e.offsetHeight>p.scrollTop+p.clientHeight)p.scrollTop=y-20;}}
const segundos=t=>{t=t.trim();if(!t)return null;const m=t.replace(',','.').match(/^(?:(\d+):)?(\d+(?:\.\d+)?)$/);if(!m)throw Error(T('Escribe el tiempo así: 1:25'));return (+m[1]||0)*60+ +m[2];};
$('#mel-ir').onclick=intenta(async()=>{
  const desde=segundos($('#mel-desde').value),hasta=segundos($('#mel-hasta').value),pista=$('#mel-pista').value,c=cancion,trozo=!!P?.base&&(desde!=null||hasta!=null);
  if(desde!=null&&hasta!=null&&hasta<=desde)throw Error(T('«Hasta» tiene que ser mayor que «desde».'));
  if(P&&!P.grabada&&P.editada&&!confirm(T('Se hará la partitura de nuevo y perderás tus correcciones. ¿Seguir?')))return;
  parar();const r=await trabajo(`/api/canciones/${c.id}/transcribir`,{pista,modo:$('#modo').value,...(trozo?{desde,hasta}:{})});if(cancion?.id!==c.id)return;
  if(trozo){const b0=P.pulsos,ua=aPulso(b0,desde??0)*4-.5,ub=hasta==null?Infinity:aPulso(b0,hasta)*4-.5;parar();
    for(const e of ['melodia','facil','completa','acordes'])P.base[e]=[...P.base[e].filter(n=>n[0]<ua||n[0]>=ub),...r.base[e].filter(n=>n[0]>=ua&&n[0]<ub)].sort((x,y)=>x[0]-y[0]);
    pasado=[];sel=-1;P.fase=null;reajustar(P);cambio();mostrar();$('#mel-desde').value=$('#mel-hasta').value='';aviso(T('Trozo cambiado.'));}
  else{P={titulo:c.titulo,bpm:r.bpm,pulsos:r.pulsos,factor:1,tono:r.tono,compas:r.compas,fase:null,base:r.base,afinacion:r.afinacion,modo:r.modo,estilo:P?.estilo||'melodia',cifrado:P?.cifrado??true,sencillo:P?.sencillo??false,facil:P?.facil??false,nombres:P?.nombres??true,octava:0};
    reajustar(P);nuevaPartitura();cambio();}
});
const seguro=()=>!P.editada||confirm(T('Esto recoloca todas las notas y perderás tus correcciones. ¿Seguir?'));
const opcion=(id,ev,f)=>$(id)[ev]=e=>{parar();f(e);cambio();};
opcion('#o-facil','onchange',e=>P.facil=e.target.checked);opcion('#o-nombres','onchange',e=>P.nombres=e.target.checked);
opcion('#o-cifra','onchange',e=>P.cifrado=e.target.checked);
$$('#estilos button').forEach(b=>b.onclick=()=>{if(b.dataset.e===P.estilo||!seguro())return;parar();P.estilo=b.dataset.e;P.octava=0;pasado=[];sel=-1;reajustar(P);cambio(true);});
opcion('#o-ritmo','onchange',e=>{if(seguro()){P.sencillo=e.target.checked;pasado=[];sel=-1;reajustar(P);}});
opcion('#o-baja','onclick',()=>P.octava=Math.max(-2,P.octava-1));opcion('#o-sube','onclick',()=>P.octava=Math.min(2,P.octava+1));
opcion('#o-compas','onchange',e=>{pasado=[];P.compas=+e.target.value;recolocar(P);});opcion('#o-fase','onclick',()=>{pasado=[];moverCompas(P);});
const factor=k=>()=>{if(seguro()){P.factor*=k;P.fase=null;pasado=[];sel=-1;uPos=0;reajustar(P);}};opcion('#o-mitad','onclick',factor(.5));opcion('#o-doble','onclick',factor(2));
$('#p-vel').oninput=e=>{$('#pr-vel').value=e.target.value;$('#pr-vel-n').value=e.target.value+' %';$('#p-vel-n').value=e.target.value+' %';if(son?.part){parar();reproducir();}botones();};$('#p-con').onchange=()=>{parar();$('#p-vel').disabled=$('#p-con').checked;botones();cuadro();};
$('#g-xml').onclick=()=>bajar(new Blob([aMusicXML(P)],{type:'application/vnd.recordare.musicxml+xml'}),P.titulo+'.musicxml');
$('#g-midi').onclick=()=>{const tr=transporte(P);bajar(aMidi(P.notas.map(n=>({a:n.s/4,b:(n.s+n.d)/4-.02,m:n.m+tr})),bpmDe(P),P.compas),P.titulo+'.mid');};
async function preparaImpresion(){const z=$('#impresion');z.replaceChildren();z.style.cssText='display:block;position:absolute;left:-9999px;width:1000px';
  const o=new opensheetmusicdisplay.OpenSheetMusicDisplay(z,{backend:'svg',autoResize:false,drawPartNames:false,autoBeam:true,pageFormat:'A4_P'});await o.load(aMusicXML(P,true));o.zoom=.9;o.render();z.style.cssText='';
  for(const s of z.querySelectorAll('svg'))if(!s.getAttribute('viewBox'))s.setAttribute('viewBox',`0 0 ${s.getAttribute('width')} ${s.getAttribute('height')}`);}
$('#g-pdf').onclick=intenta(async()=>{parar();await preparaImpresion();const t=document.title;document.title=P.titulo;print();document.title=t;});

// ---------- editor de notas ----------
const AN=11,AL=12;let arr=null;
function rango(){const m=P.notas.map(n=>n.m),a=m.length?Math.min(...m):60,b=m.length?Math.max(...m):72;const c=Math.round((a+b)/2),mitad=Math.max(10,Math.ceil((b-a)/2)+4);return [c-mitad,c+mitad];}
let rg=null;
function rollo(){if(!P||vista!=='partitura')return;const z=$('#rollo'),c=z.querySelector('canvas'),k=devicePixelRatio;if(!arr)rg=rango();const [lo,hi]=rg,w=z.clientWidth,h=(hi-lo+1)*AL;
  $('#rollo-ancho').style.width=Math.max(w,(finPart()+P.compas*8)*AN+44)+'px';if(c.width!==(w*k|0)||c.height!==(h*k|0)){c.width=w*k;c.height=h*k;c.style.width=w+'px';c.style.height=h+'px';}
  let sx=z.scrollLeft;const u=posUnidad(),px=u*AN+44;if((son||salta)&&(px-sx>w*.85||px-sx<44))z.scrollLeft=sx=Math.max(0,px-w*.15);
  const g=c.getContext('2d');g.setTransform(k,0,0,k,0,0);const tr=transporte(P),q=quintasDe(P,tr);
  for(let m=lo;m<=hi;m++){const y=(hi-m)*AL;g.fillStyle=[1,3,6,8,10].includes(mod(m+tr,12))?'#dfe2d8':'#f3f4ef';g.fillRect(0,y,w,AL);}
  for(let t=Math.floor(sx/AN/4)*4;t*AN-sx<w;t+=4){g.fillStyle=t%(P.compas*4)?'#c9cdc2':'#7d867d';g.fillRect(44+t*AN-sx,0,1,h);}
  g.font='600 11px "Segoe UI",sans-serif';g.textBaseline='middle';
  P.notas.forEach((n,i)=>{const x=44+n.s*AN-sx,y=(hi-n.m)*AL,an=n.d*AN-1;if(x+an<44||x>w)return;g.fillStyle=i===sel?'#c8431a':u>=n.s&&u<n.s+n.d&&son?'#ef7a4f':['#2f5f57','#77895f','#3b5b8c'][vozDe(n)];g.fillRect(x,y+.5,an,AL-1);
    if(an>24){g.fillStyle=u>=n.s&&u<n.s+n.d&&son&&i!==sel?'#1f2422':'#fff';g.fillText(deletrear(n.m+tr,q).nombre,x+3,y+AL/2+.5);}});
  if(px-sx>=44){g.fillStyle='#1f2422';g.fillRect(px-sx,0,2,h);}
  g.fillStyle='#262a28';g.fillRect(0,0,44,h);g.fillStyle='#e9ebe4';for(let m=lo;m<=hi;m++)if(![1,3,6,8,10].includes(mod(m+tr,12)))g.fillText(NOMBRE[BLANCA[mod(m+tr,12)]]+(Math.floor((m+tr)/12)-1),5,(hi-m)*AL+AL/2+.5);
}
const recordar=()=>{pasado.push(JSON.stringify([P.notas,P.inicio]));if(pasado.length>100)pasado.shift();};
const donde=e=>{const z=$('#rollo'),r=z.querySelector('canvas').getBoundingClientRect(),x=e.clientX-r.left;return {u:(x-44+z.scrollLeft)/AN,m:rg[1]-Math.floor((e.clientY-r.top)/AL),lat:x<44};};
const buscar=q=>P.notas.findLastIndex(n=>n.m===q.m&&q.u>=n.s&&q.u<n.s+n.d);
let vozEd;const oir=m=>{audio();vozEd=tocarNota(ctx,sal.ent,m+transporte(P),ctx.currentTime);vozEd.parar(ctx.currentTime+.3);};
{const c=$('#rollo canvas'),z=$('#rollo');
c.onpointerdown=e=>{if(e.button)return;const q=donde(e);if(q.lat||q.u<0)return;parar();c.setPointerCapture(e.pointerId);const g=P.sencillo?2:1;let i=buscar(q);const antes=JSON.stringify([P.notas,P.inicio]);let nueva=false;
  if(i<0){const n={s:Math.floor(q.u/g)*g,d:4,m:q.m,v:dosManos(P)?+$('#ed-voz').value:0};P.notas.push(n);i=P.notas.length-1;nueva=true;}
  const n=P.notas[i];sel=i;oir(n.m);arr={i,q,o:{...n},antes,nueva,borde:nueva||q.u>n.s+n.d-Math.min(1,n.d*.3),g};opciones();rollo();};
c.onpointermove=e=>{const q=donde(e);if(!arr){const i=q.lat?-1:buscar(q),n=P?.notas[i];c.style.cursor=!n?'crosshair':q.u>n.s+n.d-Math.min(1,n.d*.3)?'ew-resize':'grab';return;}
  const n=P.notas[arr.i],{o,g}=arr;if(arr.borde){if(!arr.nueva||Math.abs(q.u-arr.q.u)>1)n.d=Math.max(g,Math.round((arr.nueva?q.u-o.s:o.d+q.u-arr.q.u)/g)*g);}
  else{n.s=Math.max(0,o.s+Math.round((q.u-arr.q.u)/g)*g);const m=Math.max(rg[0],Math.min(rg[1],o.m+q.m-arr.q.m));if(m!==n.m){n.m=m;oir(m);}}rollo();};
c.onpointerup=c.onpointercancel=()=>{if(!arr)return;const n=P.notas[arr.i],{o,nueva,antes}=arr;arr=null;
  if(nueva||n.s!==o.s||n.d!==o.d||n.m!==o.m){pasado.push(antes);P.editada=true;const s=n.s,f=n.s+n.d;
    // la nota que tocas manda sobre las que pisa
    P.notas=ordenar(P.notas.flatMap(x=>{if(x===n||vozDe(x)!==vozDe(n)||vozDe(n)&&x.m!==n.m)return [x];if(x.s>=s&&x.s<f)return x.s+x.d>f?[{...x,d:x.s+x.d-f,s:f}]:[];return [x];}));sel=P.notas.findIndex(x=>x.s===s&&x.m===n.m&&vozDe(x)===vozDe(n));cambio();}
  opciones();rollo();};
c.ondblclick=e=>{const i=buscar(donde(e));if(i>=0){sel=i;borrarNota();}};z.onscroll=()=>rollo();}
function borrarNota(){if(sel<0||!P?.notas[sel])return;recordar();P.notas.splice(sel,1);P.editada=true;sel=-1;cambio();}
function deshacer(){if(!pasado.length)return;[P.notas,P.inicio]=JSON.parse(pasado.pop());sel=-1;cambio();}
$('#ed-borrar').onclick=borrarNota;$('#ed-deshacer').onclick=deshacer;

// ---------- piano ----------
const TECLAS={};['KeyZ','KeyS','KeyX','KeyD','KeyC','KeyV','KeyG','KeyB','KeyH','KeyN','KeyJ','KeyM'].forEach((k,i)=>TECLAS[k]=48+i);
['KeyQ','Digit2','KeyW','Digit3','KeyE','KeyR','Digit5','KeyT','Digit6','KeyY','Digit7','KeyU','KeyI','Digit9','KeyO','Digit0','KeyP'].forEach((k,i)=>TECLAS[k]=60+i);
const LETRA=Object.fromEntries(Object.entries(TECLAS).map(([k,m])=>[m,k.replace(/Key|Digit/,'')])),tecla={},vivas={};let octTeclado=0,pulsadas=new Set(),encendidas=[],grab=null,toma=null;
function hacerPiano(){const z=$('#piano'),lo=36,hi=96,neg=m=>[1,3,6,8,10].includes(m%12);let n=0;const W=36;z.replaceChildren();
  for(let m=lo;m<=hi;m++){const b=document.createElement('div');b.className='tecla '+(neg(m)?'negra':'blanca');b.dataset.m=m;const L=LETRA[m-octTeclado*12];
    b.innerHTML=(L?`<i>${L}</i>`:'')+(neg(m)?'':NOMBRE[BLANCA[m%12]]+(m%12?'':m/12-1));
    if(neg(m)){b.style.left=(n-.32)/W*100+'%';b.style.width=.64/W*100+'%';}else{b.style.left=n/W*100+'%';b.style.width=1/W*100+'%';n++;}tecla[m]=b;z.append(b);}}
function encender(ms){encendidas=ms;for(const m in tecla)tecla[m].classList.toggle('on',ms.includes(+m)||pulsadas.has(+m));}
function abajo(m){if(m<21||m>108||pulsadas.has(m))return;audio();vivas[m]?.parar(ctx.currentTime);vivas[m]=tocarNota(ctx,sal.ent,m,ctx.currentTime);pulsadas.add(m);encender(encendidas);if(ej)comprobarNota(m);if(grab)grab.act[m]=ctx.currentTime-grab.t0;}
function arriba(m){if(!pulsadas.delete(m))return;encender(encendidas);if(!sinte.sostenido){vivas[m]?.parar(ctx.currentTime);delete vivas[m];}
  if(grab&&grab.act[m]!=null){grab.notas.push({a:Math.max(0,grab.act[m]),b:Math.max(.05,ctx.currentTime-grab.t0),m});delete grab.act[m];}}
const soltarSost=()=>{for(const m in vivas)if(!pulsadas.has(+m)){vivas[m].parar(ctx.currentTime);delete vivas[m];}};
{const z=$('#piano'),dedo={};const cual=e=>+document.elementFromPoint(e.clientX,e.clientY)?.closest?.('.tecla')?.dataset.m||null;
z.onpointerdown=e=>{e.preventDefault();z.setPointerCapture(e.pointerId);const m=cual(e);dedo[e.pointerId]=m;if(m)abajo(m);};
z.onpointermove=e=>{if(!(e.pointerId in dedo))return;const m=cual(e),d=dedo[e.pointerId];if(m!==d){if(d)arriba(d);dedo[e.pointerId]=m;if(m)abajo(m);}};
z.onpointerup=z.onpointercancel=e=>{const d=dedo[e.pointerId];if(d)arriba(d);delete dedo[e.pointerId];};}
const teclaDe={};
addEventListener('keydown',e=>{const el=e.target;if(el.matches('input:not([type=checkbox]):not([type=range]),select')||e.altKey)return;
  if(e.ctrlKey||e.metaKey){if(e.code==='KeyZ'&&vista==='partitura'){e.preventDefault();deshacer();}return;}
  if(e.code==='Space'){if(el.matches('button,input'))el.blur();e.preventDefault();if(vista==='youtube'){if(!e.repeat)ytAlternar();return;}if(!e.repeat&&!$('#play').disabled)$('#play').click();return;}
  if((e.code==='ArrowLeft'||e.code==='ArrowRight')&&!el.matches('input[type=range]')&&['mezcla','partitura','practica'].includes(vista)&&!$('#play').disabled){e.preventDefault();return mueve(salto(e.code==='ArrowLeft'?-5:5));}
  if((e.code==='Delete'||e.code==='Backspace')&&vista==='partitura'){e.preventDefault();return borrarNota();}
  if(e.code in TECLAS&&!e.repeat){const m=TECLAS[e.code]+octTeclado*12;teclaDe[e.code]=m;abajo(m);}});
addEventListener('keyup',e=>{if(e.code==='ArrowLeft'||e.code==='ArrowRight')suelta();if(e.code==='Space')e.preventDefault();if(e.code in teclaDe){arriba(teclaDe[e.code]);delete teclaDe[e.code];}});
addEventListener('blur',()=>{[...pulsadas].forEach(arriba);suelta();});

// ---------- sonido y grabación ----------
$('#sonidos').replaceChildren(...Object.entries(SONIDOS).map(([k,n])=>{const b=document.createElement('button');b.textContent=T(n);b.setAttribute('role','radio');b.onclick=()=>{sinte.sonido=k;marcar();audio();pedirSonido().then(()=>{const m=k==='bajo'?40:60;abajo(m);setTimeout(()=>arriba(m),500);});};b.dataset.k=k;return b;}));
const marcar=()=>$$('#sonidos button').forEach(b=>{const a=b.dataset.k===sinte.sonido;b.classList.toggle('activo',a);b.setAttribute('aria-checked',a);});marcar();
for(const [k,[n,v]] of Object.entries(MANDOS)){const l=document.createElement('label');l.innerHTML=`<span>${T(n)}</span><output>${v*100|0}</output><input type="range" min="0" max="1" step=".01" value="${v}">`;
  l.querySelector('input').oninput=e=>{sinte[k]=+e.target.value;l.querySelector('output').value=Math.round(sinte[k]*100);sal?.ajustar();};$('#mandos').append(l);}
{const d=document.createElement('div');d.className='fila';d.innerHTML='<label><input type="checkbox"> '+T('Pedal de sostenido')+'</label><span class="grupo">'+T('Octava del teclado')+' <button aria-label="'+T('Bajar octava')+'">−</button><button aria-label="'+T('Subir octava')+'">+</button></span>';
d.querySelector('input').onchange=e=>{sinte.sostenido=e.target.checked;if(!sinte.sostenido)soltarSost();};const [a,b]=d.querySelectorAll('button');a.onclick=()=>{octTeclado=Math.max(-1,octTeclado-1);hacerPiano();};b.onclick=()=>{octTeclado=Math.min(1,octTeclado+1);hacerPiano();};$('#mandos').after(d);}
function clic(t,fuerte){const o=ctx.createOscillator(),g=ctx.createGain();o.frequency.value=fuerte?1600:1100;g.gain.setValueAtTime(.25,t);g.gain.exponentialRampToValueAtTime(.001,t+.05);o.connect(g).connect(ctx.destination);o.start(t);o.stop(t+.06);}
$('#rec').onclick=()=>{audio();if(grab){const g=grab;for(const m of [...pulsadas])arriba(m);clearInterval(g.id);grab=null;$('#rec').textContent=T('Grabar');$('#rec').classList.remove('activo');$('#rec-bpm').disabled=false;
    const l=g.notas.sort((a,b)=>a.a-b.a);if(l.length)toma={notas:l,bpm:g.bpm,p:{...sinte}};$('#toma').hidden=!toma;$('#rec-estado').textContent=l.length?T('{0} notas grabadas',l.length):T('No has tocado ninguna nota.');return;}
  parar();const bpm=Math.max(40,Math.min(220,+$('#rec-bpm').value||90)),q=60/bpm,metro=$('#rec-metro').checked,t0=ctx.currentTime+(metro?4*q+.1:.05);let k=metro?-4:0;
  grab={t0,bpm,notas:[],act:{}};$('#rec-bpm').disabled=true;const bucle=()=>{if(metro)while(t0+k*q<ctx.currentTime+.2){clic(Math.max(ctx.currentTime,t0+k*q),mod(k,4)===0);k++;}
    const s=ctx.currentTime-t0;$('#rec-estado').textContent=s<0?T('Empieza en {0}',Math.ceil(-s/q)):T('Grabando {0}',reloj(s));};bucle();grab.id=setInterval(bucle,60);$('#rec').textContent=T('Parar');$('#rec').classList.add('activo');};
$('#t-oir').onclick=()=>{audio();const t=ctx.currentTime+.05;for(const n of toma.notas)tocarNota(ctx,sal.ent,n.m,t+n.a,toma.p,.8).parar(t+n.b);};
$('#t-wav').onclick=intenta(async()=>bajar(await grabacionAWav(toma.notas,toma.p),T('Grabación')+'.wav'));
$('#t-midi').onclick=()=>{const k=toma.bpm/60;bajar(aMidi(toma.notas.map(n=>({a:n.a*k,b:n.b*k,m:n.m})),toma.bpm),T('Grabación')+'.mid');};
$('#t-part').onclick=intenta(async()=>{if(P?.grabada&&P.editada&&!confirm(T('Se sustituirá la partitura de tu grabación anterior. ¿Seguir?')))return;parar();await guardarYa();const q=60/toma.bpm,ult=Math.max(...toma.notas.map(n=>n.b));
  // melodía: si suenan varias notas a la vez, se queda la más aguda
  const l=toma.notas.filter(n=>!toma.notas.some(o=>o!==n&&o.m>n.m&&o.a<n.a+.06&&o.b>n.a+.03)).map(n=>({...n})),peso=Array(12).fill(0);toma.notas.forEach(n=>peso[n.m%12]+=n.b-n.a);
  const M=[6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88],m=[6.33,2.68,3.52,5.38,2.6,3.53,2.54,4.75,3.98,2.69,3.34,3.17],corr=(a,b)=>{const x=a.reduce((s,v)=>s+v)/12,y=b.reduce((s,v)=>s+v)/12;let n=0,p=0,q=0;for(let i=0;i<12;i++){n+=(a[i]-x)*(b[i]-y);p+=(a[i]-x)**2;q+=(b[i]-y)**2;}return n/Math.sqrt(p*q||1);};
  let mejor=[-2];for(let t=0;t<12;t++)for(const [w,n] of [[M,'mayor'],[m,'menor']]){const c=corr(peso.map((_,i)=>peso[(i+t)%12]),w);if(c>mejor[0])mejor=[c,t,n];}
  P={titulo:T('Mi grabación'),grabada:true,bpm:toma.bpm,pulsos:Array.from({length:Math.ceil(ult/q)+10},(_,i)=>(i-1)*q),factor:1,tono:{tonica:mejor[1],modo:mejor[2]},compas:4,fase:1,crudas:l,sencillo:true,facil:false,nombres:true,octava:0};
  reajustar(P);ir('partitura');nuevaPartitura();});

// ---------- idioma ----------
$('#idioma').value=IDIOMA;
$('#idioma').onchange=async e=>{try{if(ocupada)throw Error(T('Espera a que termine lo que está en marcha.'));
    if(P?.grabada&&!confirm(T('Se perderá la partitura de tu grabación. ¿Seguir?')))return e.target.value=IDIOMA;
    parar();await guardarYa();await json('/api/ajustes',{idioma:e.target.value},'PUT');sessionStorage.setItem('volver',JSON.stringify([cancion?.id,vista]));location.reload();
  }catch(x){e.target.value=IDIOMA;aviso(x.message,true);}};
function volverDondeEstaba(){let v;try{v=JSON.parse(sessionStorage.getItem('volver'));sessionStorage.removeItem('volver');}catch{}if(!v)return;ir(v[1]);const c=canciones.find(x=>x.id===v[0]);if(c)intenta(abrir)(c);}

// ---------- arranque ----------
function ir(v){if(v!==vista){antes=null;parar();if(vista==='youtube')ytPausa();}vista=v;$('#transporte').hidden=v==='youtube'||v==='convertir';$('#piano-zona').hidden=v==='convertir';$('#mover').hidden=v!=='partitura'&&v!=='practica';$('#calidad').hidden=v!=='mezcla'&&v!=='partitura';$$('nav [role=tab]').forEach(b=>b.setAttribute('aria-selected',b.dataset.vista===v));$$('.vista').forEach(s=>s.hidden=s.id!=='v-'+v);if(v==='partitura')pintar(true);botones();salta=true;cuadro();salta=false;}
$$('nav [role=tab]').forEach(b=>b.onclick=()=>ir(b.dataset.vista));
$('#archivo').onchange=e=>{const f=[...e.target.files];e.target.value='';importar(f);};
let dentro=0;addEventListener('dragenter',e=>{e.preventDefault();if(e.dataTransfer.types.includes('Files')){dentro++;$('#soltar').hidden=false;}});addEventListener('dragleave',()=>{if(--dentro<=0){dentro=0;$('#soltar').hidden=true;}});
addEventListener('dragover',e=>e.preventDefault());addEventListener('drop',e=>{e.preventDefault();dentro=0;$('#soltar').hidden=true;if(e.dataTransfer.files.length)importar([...e.dataTransfer.files]);});
let redT;addEventListener('resize',()=>{clearTimeout(redT);redT=setTimeout(()=>{ondas();if(P&&vista==='partitura'){pintar();rollo();}caida();},200);});
addEventListener('beforeunload',e=>{if(guardaT||ocupada)e.preventDefault();});
hacerPiano();
addEventListener('DOMContentLoaded',intenta(async()=>{await listar();volverDondeEstaba();const e=await(await api('/api/estado')).json();$('#modo-nota').textContent=T(e.gpu?'Vale para separar las pistas y para crear la partitura.':'Sin gráfica NVIDIA, la rápida puede pasar de 5 minutos.');$('#equipo').textContent=e.gpu?T('Usa tu gráfica: {0}',e.gpu):T(e.dispositivo?'Sin gráfica compatible: separar tardará varios minutos.':'Falta instalar el separador de pistas.');}));
