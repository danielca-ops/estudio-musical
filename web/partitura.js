// Lógica de la partitura. Unidad de tiempo: semicorchea (4 por pulso).
const mod=(a,n)=>((a%n)+n)%n;
const QUINTAS=[0,-5,2,-3,4,-1,6,1,-4,3,-2,5];
// las teclas blancas ajenas a la tonalidad se escriben con su nombre normal (Fa, no Mi♯)
const BLANCA={0:'C',2:'D',4:'E',5:'F',7:'G',9:'A',11:'B'};
const NOMBRE=IDIOMA==='en'?{C:'C',D:'D',E:'E',F:'F',G:'G',A:'A',B:'B'}:{C:'Do',D:'Re',E:'Mi',F:'Fa',G:'Sol',A:'La',B:'Si'};
const pulsosDe=P=>{const b=P.pulsos;if(P.factor===2)return b.flatMap((x,i)=>i+1<b.length?[x,(x+b[i+1])/2]:[x]);if(P.factor===.5)return b.filter((_,i)=>i%2===0);return b;};
function aTiempo(b,p){const n=b.length,i=Math.max(0,Math.min(n-2,Math.floor(p)));return b[i]+(p-i)*(b[i+1]-b[i]);}
function aPulso(b,t){let lo=0,hi=b.length-1;while(hi-lo>1){const k=(lo+hi)>>1;b[k]<=t?lo=k:hi=k;}return lo+(t-b[lo])/(b[lo+1]-b[lo]);}
const tiempoDe=(P,u)=>aTiempo(P._b??=pulsosDe(P),P.inicio+u/4);
const unidadDe=(P,t)=>(aPulso(P._b??=pulsosDe(P),t)-P.inicio)*4;
const bpmDe=P=>Math.round(P.bpm*P.factor);

// Voces: 0 melodía (mano derecha), 1 acompañamiento de la derecha, 2 mano izquierda.
// La melodía va de una en una; las otras dos voces admiten acordes.
const vozDe=n=>n.v||0;
function ordenar(ns){const r=[];
  for(const v of [0,1,2]){const l=ns.filter(n=>vozDe(n)===v&&n.d>0&&n.s>=0).map(n=>({s:n.s,d:n.d,m:n.m,v})).sort((a,b)=>a.s-b.s||b.d-a.d);
    if(!v){let u;for(const n of l){if(u&&u.s===n.s)continue;if(u&&u.s+u.d>n.s)u.d=n.s-u.s;r.push(u=n);}continue;}
    const g=[];for(const n of l){const u=g[g.length-1];if(u&&u.s===n.s){if(!u.l.some(x=>x.m===n.m))u.l.push(n);}else g.push({s:n.s,l:[n]});}
    g.forEach((x,i)=>{const d=Math.min(Math.max(...x.l.map(n=>n.d)),(g[i+1]?.s??Infinity)-x.s);for(const n of x.l){n.d=d;
      if(v===1&&r.some(o=>o.v===0&&o.m===n.m&&o.s<n.s+d&&o.s+o.d>n.s))continue;r.push(n);}});}
  return r.sort((a,b)=>a.s-b.s||a.v-b.v||a.m-b.m);}
const dosManos=P=>P.notas.some(n=>vozDe(n)===2);

// Ajusta notas en segundos a la rejilla. Devuelve posiciones absolutas (desde el pulso 0)
function ajustar(P,crudas){
  const b=P._b=pulsosDe(P),g=P.sencillo?2:1;let x=0,y=0;
  const u=crudas.map(n=>[aPulso(b,n.a)*4,aPulso(b,n.b)*4,n.m]);
  for(const [s] of u){x+=Math.cos(Math.PI*s);y+=Math.sin(Math.PI*s);}
  // retraso común de toda la melodía respecto al pulso
  const desv=Math.hypot(x,y)/u.length>.3?Math.max(-.6,Math.min(.6,Math.atan2(y,x)/Math.PI)):0;
  const r=[];
  for(const [s,e,m] of u){let q=Math.round((s-desv)/g)*g;const p=r[r.length-1];
    if(p&&q<=p.s){if(s-desv-p.s>g*.3&&e-s>g*.6)q=p.s+g;else{if(e-s>p.largo){p.m=m;p.largo=e-s;}continue;}}
    r.push({s:q,fin:Math.round((e-desv)/g)*g,m,largo:e-s});}
  return r.map((n,i)=>{const sig=r[i+1]?.s??Infinity;let f=Math.min(Math.max(n.fin,n.s+g),sig);
    // las respiraciones cortas no se escriben como silencio
    if(sig-f<=2||(sig-f<=3&&f-n.s>=4))f=sig;if(f===Infinity)f=n.s+4;return {s:n.s,d:f-n.s,m:n.m};});
}
// Partituras hechas por la app: el servidor ya las entrega en el compás
function desdeBase(P){
  const f=P.factor,g=P.sencillo?2:1,c=P.compas,e=x=>f===1?x:Math.round(x*f);
  const l=P.base[P.estilo].map(([s,d,m,v])=>{const a=Math.round(e(s)/g)*g,b=Math.round(e(s+d)/g)*g;return {s:a,d:Math.max(g,b-a),m,v};}).sort((a,b)=>a.s-b.s);
  P.fase??=mod(Math.floor(P.base.fase*f),c);
  const p0=l.length?Math.floor(l[0].s/4):0;P.inicio=p0-mod(p0-P.fase,c);
  P.notas=ordenar(l.map(n=>({...n,s:n.s-P.inicio*4})));
  P.acordes=P.base.acordes.map(([s,d,t,k])=>({s:Math.round(e(s)/2)*2-P.inicio*4,d:e(d),t,k})).filter(x=>x.s+x.d>0).map(x=>x.s<0?{...x,s:0,d:x.d+x.s}:x);
  P.editada=false;
}
function reajustar(P){
  P._b=pulsosDe(P);if(P.base)return desdeBase(P);
  const n=ajustar(P,P.crudas),c=P.compas;
  const peso=Array(c).fill(0);for(const x of n)if(x.s%4===0)peso[mod(x.s/4,c)]+=Math.min(x.d,12);
  if(P.fase==null)P.fase=peso.indexOf(Math.max(...peso));
  const p0=Math.floor(n[0].s/4);P.inicio=p0-mod(p0-P.fase,c);
  P.notas=ordenar(n.map(x=>({...x,s:x.s-P.inicio*4})));P.editada=false;
}
const mover=(P,k)=>{for(const n of P.notas)n.s+=k;for(const a of P.acordes||[])a.s+=k;};
function moverCompas(P){const c=P.compas*4;P.fase=mod((P.fase??0)-1,P.compas);P.inicio--;mover(P,4);
  while(P.notas.length&&P.notas[0].s>=c){mover(P,-c);P.inicio+=P.compas;}}
function recolocar(P){if(!P.notas.length)return;const c=P.compas*4,k=Math.floor(P.notas[0].s/c);if(k){mover(P,-c*k);P.inicio+=P.compas*k;}}

function transporte(P){
  let t=0;if(P.facil){t=mod((P.tono.modo==='mayor'?0:9)-P.tono.tonica,12);if(t>6)t-=12;}
  if(P.base&&P.estilo!=='melodia')return t+12*(P.octava||0);  // las dos manos ya vienen en su sitio
  const o=P.notas.map(n=>n.m).sort((a,b)=>a-b),med=o.length?o[o.length>>1]:69;
  return t+12*Math.round((69-med-t)/12)+12*(P.octava||0);
}
const quintasDe=(P,tr=transporte(P))=>QUINTAS[mod(P.tono.tonica+tr+(P.tono.modo==='menor'?3:0),12)];
function deletrear(m,q){for(let n=q-3;n<=q+8;n++)if(mod(n*7,12)===mod(m,12)){if(n>q+5&&mod(m,12) in BLANCA)n=mod(n+13,12)-1;const alt=Math.floor((n+1)/7),letra='FCGDAEB'[mod(n+1,7)];
  return {letra,alt,oct:Math.floor((m-alt)/12)-1,nombre:NOMBRE[letra]+(alt>0?'♯'.repeat(alt):'♭'.repeat(-alt))};}}
function nombreTono(P,tr){const q=quintasDe(P,tr),t=deletrear(mod(P.tono.tonica+tr,12)+60,q);return `${t.nombre} ${T(P.tono.modo)}`;}

const TIPOS={16:['whole',0],12:['half',1],8:['half',0],6:['quarter',1],4:['quarter',0],3:['eighth',1],2:['eighth',0],1:['16th',0]};
function trocear(pos,largo,silencio){const r=[];while(largo>0){
  const d=[16,12,8,6,4,3,2,1].find(d=>d<=largo&&(d===16?pos===0:d===12||d===8?pos%4===0&&(!silencio||pos%8===0||d===12&&pos===0):d===6||d===3?pos%4===0||(d===3&&pos%4===1&&!silencio):
    d===4?pos%(silencio?4:2)===0:d===2?pos%2===0||(pos%4===1&&!silencio):true));
  r.push(d);pos+=d;largo-=d;}return r;}
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
// acordes: t = nota fundamental (0-11), k = tipo
const CIFRA={'':['major',''],m:['minor','m'],'7':['dominant','7'],maj7:['major-seventh','maj7'],m7:['minor-seventh','m7'],dim:['diminished','dim'],sus4:['suspended-fourth','sus4'],aug:['augmented','aug'],'5':['power','5']};
const nombreAcorde=(a,tr,q)=>deletrear(mod(a.t+tr,12)+60,q).nombre+CIFRA[a.k][1];
function aMusicXML(P,ver){
  const tr=transporte(P),q=quintasDe(P,tr),C=P.compas*4,fin=P.notas.length?Math.max(...P.notas.map(n=>n.s+n.d)):C;
  const nc=Math.max(1,Math.ceil(fin/C)),dos=dosManos(P),V=[0,1,2].map(()=>Array.from({length:nc},()=>[])),lleno=[0,1,2].map(()=>Array(nc).fill(false));
  const hayV1=Array(nc).fill(false);for(const n of P.notas)if(vozDe(n)===1)for(let c=n.s/C|0;c<=((n.s+n.d-1)/C|0);c++)hayV1[c]=true;
  // ms: alturas que suenan a la vez (null = silencio)
  const poner=(v,s,d,ms)=>{const total=[];let p=s,resto=d;while(resto>0){const k=Math.min(resto,C-p%C);
      if(!ms&&k===C)total.push([p,C,true]);else{let o=p;for(const t of trocear(p%C,k,!ms)){total.push([o,t]);o+=t;}}p+=k;resto-=k;}
    const num=[1,2,5][v],pent=dos?`<staff>${v===2?2:1}</staff>`:'';
    total.forEach(([p,d,entero],i)=>{const c=p/C|0,[tipo,punt]=TIPOS[d],a=i>0,z=i<total.length-1;
      if(!ms&&v===1){V[1][c].push(`<forward><duration>${d}</duration><voice>2</voice>${pent}</forward>`);return;}
      lleno[v][c]||=!!ms;
      (ms||[null]).forEach((m,j)=>{const t=ms?deletrear(m+tr,q):null;let x='<note>'+(j?'<chord/>':'');
        x+=t?`<pitch><step>${t.letra}</step>${t.alt?`<alter>${t.alt}</alter>`:''}<octave>${t.oct}</octave></pitch>`:entero?'<rest measure="yes"/>':'<rest/>';
        x+=`<duration>${d}</duration>`;if(t){if(a)x+='<tie type="stop"/>';if(z)x+='<tie type="start"/>';}
        x+=`<voice>${num}</voice>`;if(!entero)x+=`<type>${tipo}</type>${punt?'<dot/>':''}`;
        if(t&&v<2&&hayV1[c]&&d<16)x+=`<stem>${v?'down':'up'}</stem>`;x+=pent;
        if(t&&(a||z))x+=`<notations>${a?'<tied type="stop"/>':''}${z?'<tied type="start"/>':''}</notations>`;
        if(t&&P.nombres&&!a&&!v)x+=`<lyric number="1"><syllabic>single</syllabic><text>${t.nombre}</text></lyric>`;
        V[v][c].push(x+'</note>');});});};
  for(const v of dos?[0,1,2]:[0,1]){let pos=0;const l=P.notas.filter(n=>vozDe(n)===v);if(v===1&&!l.length)continue;
    for(let i=0;i<l.length;){const n=l[i],ms=[];while(i<l.length&&l[i].s===n.s)ms.push(l[i++].m);if(n.s>pos)poner(v,pos,n.s-pos,null);poner(v,n.s,n.d,ms);pos=n.s+n.d;}
    if(pos<nc*C)poner(v,pos,nc*C-pos,null);}
  const cifras=c=>{if(!P.cifrado||!P.acordes)return'';const l=P.acordes.filter(a=>a.s<(c+1)*C&&a.s>=c*C);if(!l.length)return'';let p=c*C,x='';
    for(const a of l){if(a.s>p)x+=`<forward><duration>${a.s-p}</duration></forward>`;p=a.s;const t=deletrear(mod(a.t+tr,12)+60,q);
      x+=ver&&IDIOMA!=='en'?`<direction placement="above"><direction-type><words font-weight="bold">${nombreAcorde(a,tr,q)}</words></direction-type>${dos?'<staff>1</staff>':''}</direction>`:
        `<harmony placement="above"><root><root-step>${t.letra}</root-step>${t.alt?`<root-alter>${t.alt}</root-alter>`:''}</root><kind text="${CIFRA[a.k][1]}">${CIFRA[a.k][0]}</kind>${dos?'<staff>1</staff>':''}</harmony>`;}
    return x+(p>c*C?`<backup><duration>${p-c*C}</duration></backup>`:'');};
  const clave=(n,l,i)=>`<clef${dos?` number="${i}"`:''}><sign>${n}</sign><line>${l}</line></clef>`,atras=`<backup><duration>${C}</duration></backup>`;
  return `<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.1 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">\n<score-partwise version="3.1"><work><work-title>${esc(P.titulo)}</work-title></work><part-list><score-part id="P1"><part-name>${dos?'Piano':T('Piano, mano derecha')}</part-name></score-part></part-list><part id="P1">`+
    Array.from({length:nc},(_,c)=>`<measure number="${c+1}">`+(c?'':`<attributes><divisions>4</divisions><key><fifths>${q}</fifths><mode>${P.tono.modo==='mayor'?'major':'minor'}</mode></key><time><beats>${P.compas}</beats><beat-type>4</beat-type></time>${dos?'<staves>2</staves>':''}${clave('G',2,1)}${dos?clave('F',4,2):''}</attributes><direction placement="above"><direction-type><metronome><beat-unit>quarter</beat-unit><per-minute>${bpmDe(P)}</per-minute></metronome></direction-type>${dos?'<staff>1</staff>':''}<sound tempo="${bpmDe(P)}"/></direction>`)+
    cifras(c)+V[0][c].join('')+(lleno[1][c]?atras+V[1][c].join(''):'')+(dos?atras+V[2][c].join(''):'')+(c===nc-1?'<barline location="right"><bar-style>light-heavy</bar-style></barline>':'')+'</measure>').join('\n')+'</part></score-partwise>';
}
// notas: {a,b,m} en pulsos
function aMidi(notas,bpm,compas=4){
  const ev=[];for(const n of notas){ev.push([Math.round(n.a*480),1,n.m],[Math.round(n.b*480),0,n.m]);}ev.sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
  const vl=n=>{const r=[n&127];while(n>>=7)r.unshift(n&127|128);return r;},us=Math.round(6e7/bpm);
  const d=[0,255,81,3,us>>16&255,us>>8&255,us&255,0,255,88,4,compas,2,24,8,0,192,0];let t=0;
  for(const [k,on,m] of ev){d.push(...vl(k-t),on?144:128,m,on?90:0);t=k;}d.push(0,255,47,0);
  const L=d.length;return new Blob([new Uint8Array([77,84,104,100,0,0,0,6,0,0,0,1,1,224,77,84,114,107,L>>24&255,L>>16&255,L>>8&255,L&255,...d])],{type:'audio/midi'});
}
