// ---------- practicar: notas que caen y espera ----------
const NEGRAS=[1,3,6,8,10],COLOR={blanca:'#5fb3a3',negra:'#2f8172',meta:'#ef7a4f',hecha:'#4f5853'};
const COLOR_IZQ={blanca:'#86a9dc',negra:'#4a72b0'};
function sitio(m){const b=tecla[m];if(!b)return null;const z=$('#piano-zona').getBoundingClientRect(),r=b.getBoundingClientRect();return [r.left-z.left,r.width];}
function caida(){
  if(vista!=='practica'||!P)return;const c=$('#caida'),k=devicePixelRatio,w=c.clientWidth,h=c.clientHeight;if(!w||!h)return;
  if(c.width!==(w*k|0)||c.height!==(h*k|0)){c.width=w*k;c.height=h*k;}const g=c.getContext('2d');g.setTransform(k,0,0,k,0,0);g.clearRect(0,0,w,h);
  const tr=transporte(P),q=quintasDe(P,tr),u=posUnidad(),alto=Math.max(11,h/28),y=s=>h-(s-u)*alto;
  g.fillStyle='#262a28';for(let m=36;m<=96;m++)if(NEGRAS.includes(m%12)){const [x,a]=sitio(m);g.fillRect(x,0,a,h);}
  g.strokeStyle='#4f5853';g.fillStyle='#aeb6ae';g.font='12px "Segoe UI",sans-serif';const C=P.compas*4;
  for(let s=Math.ceil(u/C)*C;y(s)>0;s+=C){g.beginPath();g.moveTo(0,y(s));g.lineTo(w,y(s));g.stroke();g.fillText(s/C+1,12,y(s)-5);}
  g.textAlign='center';g.font='600 13px "Segoe UI",sans-serif';
  P.notas.forEach((n,i)=>{const a=y(n.s+n.d),b=Math.min(h,y(n.s));if(b<=0||a>=h)return;const m=n.m+tr,p=sitio(m);if(!p)return;const mia=!ej||ej.es(n),viva=ej?mia&&n.s===ej.g[ej.i]?.s:son&&u>=n.s&&u<n.s+n.d,pal=vozDe(n)===2?COLOR_IZQ:COLOR;
    g.fillStyle=viva?COLOR.meta:ej&&(!mia||n.s<(ej.g[ej.i]?.s??0))?COLOR.hecha:pal[NEGRAS.includes(m%12)?'negra':'blanca'];g.beginPath();g.roundRect(p[0]+1,a+2,p[1]-2,Math.max(4,b-a-3),4);g.fill();
    if(b-a>17){g.fillStyle=viva||!NEGRAS.includes(m%12)?'#1a1d1c':'#fff';g.fillText(deletrear(m,q).nombre,p[0]+p[1]/2,b-7);}});
  g.textAlign='left';
}
function marcarMeta(){for(const m in tecla)tecla[m].classList.remove('meta');if(!ej)return;for(const m of ej.faltan)tecla[m]?.classList.add('meta');
  $('#pr-marcador').textContent=T('{0} de {1} notas · Fallos: {2}',ej.i,ej.g.length,ej.fallos);}
const apuntar=()=>{ej.faltan=new Set((ej.g[ej.i]?.ms||[]).map(m=>m+transporte(P)));};
function practicar(si){
  if(!si){if(ej){const u=ej.u;ej=null;ponerU(u);marcarMeta();$('#play').className='redondo';$('#play').setAttribute('aria-label',T('Reproducir'));}cuadro();return;}
  if(!P?.notas.length)return;audio();parar();if(uPos>=finPart()-.01)uPos=0;
  const mano=dosManos(P)?$('#pr-mano').value:'las2',es=n=>mano==='las2'||(mano==='izq')===(vozDe(n)===2),g=[];
  for(const n of P.notas)if(es(n)&&n.s>=uPos-.01){const u=g[g.length-1];if(u&&u.s===n.s)u.ms.push(n.m);else g.push({s:n.s,ms:[n.m]});}
  if(!g.length){if(uPos){uPos=0;return practicar(true);}return;}
  // las notas de la otra mano suenan solas cuando pasan
  ej={i:0,g,es,u:uPos,fallos:0,t:performance.now(),otras:P.notas.filter(n=>!es(n)&&n.s>=uPos-.01),o:0};apuntar();$('#play').className='redondo sonando';$('#play').setAttribute('aria-label',T('Parar'));marcarMeta();
  const paso=()=>{if(!ej)return;const t=performance.now(),dt=Math.min(.1,(t-ej.t)/1000);ej.t=t;const f=ej.g[ej.i].s-ej.u;
    // baja al tempo elegido y se queda quieta en la nota que toca
    if(f>0)ej.u+=Math.min(f,Math.max(dt/segU(),f*dt*2));
    while(ej.o<ej.otras.length&&ej.otras[ej.o].s<=ej.u+.01){const n=ej.otras[ej.o++];tocarNota(ctx,sal.ent,n.m+transporte(P),ctx.currentTime,sinte,fuerzaDe(n)).parar(ctx.currentTime+n.d*segU());}
    requestAnimationFrame(paso);};requestAnimationFrame(paso);
}
function comprobarNota(m){
  const ok=[...ej.faltan].find(x=>x===m||$('#pr-oct').checked&&mod(m-x,12)===0);
  if(ok!=null){ej.faltan.delete(ok);if($('#pr-oct').checked)for(const x of [...ej.faltan])if(mod(x-m,12)===0)ej.faltan.delete(x);
    if(!ej.faltan.size){ej.i++;if(ej.i>=ej.g.length){const f=ej.fallos,t=ej.g.length;practicar(false);ponerU(0);cuadro();$('#pr-marcador').textContent=T('Terminado: {0} notas. Fallos: {1}',t,f);return;}apuntar();}}
  else{ej.fallos++;const b=tecla[m];b?.classList.add('mal');setTimeout(()=>b?.classList.remove('mal'),250);}
  marcarMeta();
}
$('#pr-mano').onchange=()=>{parar();cuadro();};
$('#pr-espera').onchange=()=>{parar();$('#pr-marcador').textContent=$('#pr-espera').checked?T('Pulsa reproducir y toca la tecla marcada'):'';cuadro();};
$('#pr-inicio').onclick=()=>{const iba=!!son||!!ej;parar();ponerU(0);if(iba)$('#play').click();cuadro();};
$('#pr-vel').oninput=e=>{const v=$('#p-vel');v.value=e.target.value;v.oninput({target:v});};

// ---------- importar desde un enlace directo ----------
$('#directo form').onsubmit=e=>{e.preventDefault();intenta(async()=>{const url=$('#d-url').value.trim();if(!url)return;const c=await trabajo('/api/enlace-directo',{url});$('#d-url').value='';await listar();ir('mezcla');await abrir(c);})();};

// ---------- YouTube, con su reproductor oficial ----------
let yt=null,ytVideos=[],ytActual=null,ytBucle=[null,null],ytApi;
function ytId(t){t=t.trim();if(/^[\w-]{11}$/.test(t))return t;let u;try{u=new URL(/^https?:/.test(t)?t:'https://'+t);}catch{return null;}
  const h=u.hostname.replace(/^(www|m|music)\./,''),p=u.pathname.split('/');let id=null;
  if(h==='youtu.be')id=p[1];else if(h==='youtube.com'||h==='youtube-nocookie.com')id=u.searchParams.get('v')||(['shorts','embed','live'].includes(p[1])?p[2]:null);return /^[\w-]{11}$/.test(id||'')?id:null;}
const ytCargar=()=>ytApi??=new Promise((ok,mal)=>{const s=document.createElement('script'),t=setTimeout(()=>s.onerror(),15000);window.onYouTubeIframeAPIReady=()=>{clearTimeout(t);ok();};
  s.src='https://www.youtube.com/iframe_api';s.onerror=()=>{clearTimeout(t);ytApi=null;s.remove();mal(Error(T('No puedo conectar con YouTube. Comprueba tu conexión a internet.')));};document.head.append(s);});
const YT_ERROR={2:'Ese enlace no es válido.',5:'YouTube no ha podido reproducir este vídeo.',100:'Ese vídeo no existe o es privado.',101:'El autor de este vídeo no permite verlo fuera de YouTube.',150:'El autor de este vídeo no permite verlo fuera de YouTube.',153:'YouTube no ha aceptado el reproductor. Cierra la app y vuelve a abrirla.'};
const ytGuardar=()=>json('/api/enlaces',ytVideos,'PUT').catch(e=>aviso(e.message,true));
async function ytAbrir(id){
  await ytCargar();$('#aviso').hidden=true;ytActual=id;ytBucle=[null,null];$('#yt-mandos').hidden=false;yt?.destroy();yt=null;ytVel(1);const d=document.createElement('div');$('#yt-marco').replaceChildren(d);
  yt=new YT.Player(d,{width:'100%',height:'100%',videoId:id,host:'https://www.youtube-nocookie.com',playerVars:{rel:0,playsinline:1,hl:IDIOMA,origin:location.origin},events:{
    onReady:()=>ytVel(ytRitmo),onError:e=>aviso(T(YT_ERROR[e.data]||YT_ERROR[5]),true),
    onStateChange:()=>{const t=yt.getVideoData?.().title,v=ytVideos.find(x=>x.id===id);if(t&&v&&v.titulo!==t){v.titulo=t;ytGuardar();ytPintar();}}}});
  if(!ytVideos.some(v=>v.id===id)){ytVideos.unshift({id,titulo:T('Vídeo {0}',id)});ytGuardar();}ytPintar();ytMarcas();
}
function ytPintar(){$('#yt-lista').replaceChildren(...ytVideos.map(v=>{const li=document.createElement('li'),a=document.createElement('button'),x=document.createElement('button');li.className=v.id===ytActual?'sel':'';
  a.textContent=v.titulo;a.onclick=intenta(()=>ytAbrir(v.id));x.textContent='✕';x.setAttribute('aria-label',T('Quitar {0}',v.titulo));x.onclick=()=>{ytVideos=ytVideos.filter(o=>o!==v);ytGuardar();ytPintar();};li.append(a,x);return li;}));}
let ytRitmo=1;function ytVel(v){ytRitmo=v;yt?.setPlaybackRate?.(v);$$('#yt-vel button').forEach(b=>b.classList.toggle('activo',+b.dataset.v===v));}
$('#yt-vel').replaceChildren(...[.25,.5,.75,1].map(v=>{const b=document.createElement('button');b.dataset.v=v;b.textContent=v*100+' %';b.onclick=()=>ytVel(v);return b;}));
function ytMarcas(){const [a,b]=ytBucle;$('#yt-a').textContent=a==null?T('Inicio'):reloj(a);$('#yt-b').textContent=b==null?T('Final'):reloj(b);$('#yt-q').disabled=a==null&&b==null;}
$('#yt-a').onclick=()=>{ytBucle[0]=yt.getCurrentTime();if(ytBucle[1]!=null&&ytBucle[1]<=ytBucle[0]+.5)ytBucle[1]=null;ytMarcas();};
$('#yt-b').onclick=()=>{const t=yt.getCurrentTime();if(t<=(ytBucle[0]??0)+.5)return aviso(T('El final tiene que ir después del inicio.'),true);ytBucle[0]??=0;ytBucle[1]=t;ytMarcas();yt.seekTo(ytBucle[0],true);};
$('#yt-q').onclick=()=>{ytBucle=[null,null];ytMarcas();};
setInterval(()=>{const [a,b]=ytBucle;if(yt?.getPlayerState&&b!=null&&yt.getPlayerState()===1&&yt.getCurrentTime()>=b)yt.seekTo(a,true);},100);
const ytPausa=()=>yt?.pauseVideo?.(),ytAlternar=()=>{if(yt?.getPlayerState)yt.getPlayerState()===1?yt.pauseVideo():yt.playVideo();};
$('#yt-form').onsubmit=e=>{e.preventDefault();const id=ytId($('#yt-url').value);if(!id)return aviso(T('Eso no parece un enlace a un vídeo de YouTube.'),true);intenta(async()=>{await ytAbrir(id);$('#yt-url').value='';$('#yt-url').blur();})();};
// tras pulsar en el vídeo, el teclado vuelve al piano al sacar el ratón
addEventListener('pointermove',()=>{if(document.activeElement?.tagName==='IFRAME'){document.activeElement.blur();window.focus();}});
fetch('/api/enlaces').then(r=>r.json()).then(l=>{ytVideos=l;ytPintar();}).catch(()=>{});

// ---------- conversor por lotes ----------
$('#c-formato').onchange=e=>$('#c-cal-l').hidden=e.target.value!=='mp3';$('#c-carpeta').onclick=abrirCarpeta;
let cola=Promise.resolve();
$('#c-archivos').onchange=e=>{const fs=[...e.target.files],fmt=$('#c-formato').value,cal=$('#c-calidad').value;e.target.value='';
  for(const f of fs){const li=document.createElement('li'),n=document.createElement('span'),b=document.createElement('b');n.textContent=f.name;b.textContent=T('En espera');li.append(n,b);$('#c-lista').prepend(li);
    cola=cola.then(async()=>{b.textContent=T('Convirtiendo…');try{const r=await(await api(`/api/convertir?nombre=${encodeURIComponent(f.name)}&formato=${fmt}&calidad=${cal}`,{method:'POST',body:f,headers:{'Content-Type':'application/octet-stream'}})).json();b.textContent=T('Listo: {0}',fmt.toUpperCase());n.textContent=r.archivo;}
      catch(err){li.className='mal';b.textContent=err.message;}});}};
$('#c-yt').onsubmit=e=>{e.preventDefault();const id=ytId($('#c-yt-url').value);if(!id)return aviso(T('Eso no parece un enlace a un vídeo de YouTube.'),true);
  intenta(async()=>{const r=await trabajo('/api/convertir-youtube',{id,formato:$('#c-formato').value,calidad:$('#c-calidad').value});$('#c-yt-url').value='';guardado(r.archivo);})();};
