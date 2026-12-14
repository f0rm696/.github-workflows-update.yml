// parse.mjs — скачивает PDF расписания 21chkt.ru и собирает raspisanie.json
import { execFileSync } from "node:child_process";
import fs from "node:fs";

const BASE = "http://21chkt.ru";
const DIR = "/sites/default/files/files/Zamena/";
const FILES = {1:"1_ponedelnik.pdf",2:"2_vtornik.pdf",3:"3_sreda.pdf",4:"4_chetverg.pdf",5:"5_pyatnica.pdf"};
const OUT = "raspisanie.json";

const BELLS = {
  mtf:[[480,570],[590,680],[710,800],[810,900],[930,1020],[1030,1120],[1130,1220]],
  wt: [[480,570],[590,680],[710,800],[850,940],[960,1050],[1060,1150],[1160,1250]]
};
const MONTH_RE = /(январ\w*|феврал\w*|март\w*|апрел\w*|ма[йя]\w*|июн\w*|июл\w*|август\w*|сентябр\w*|октябр\w*|ноябр\w*|декабр\w*)/i;
const LAT2CYR = {A:"А",B:"В",C:"С",E:"Е",H:"Н",K:"К",M:"М",O:"О",P:"Р",T:"Т",X:"Х",Y:"У"};

function normGroup(g){
  let s=(g||"").toUpperCase().replace(/Ё/g,"Е");
  s=s.replace(/[ABCEHKMOPTXY]/g,c=>LAT2CYR[c]);
  return s.replace(/[^А-Я0-9]/g,"");
}
function monthIdx(w){
  w=w.toLowerCase();
  const roots=["январ","феврал","март","апрел","ма","июн","июл","август","сентябр","октябр","ноябр","декабр"];
  for(let i=0;i<12;i++) if(w.indexOf(roots[i])===0) return i;
  return -1;
}
function bellsFor(d){ return (d===3||d===4)?BELLS.wt:BELLS.mtf; }
function fmtMin(m){ return Math.floor(m/60)+":"+("0"+(m%60)).slice(-2); }
function clean(txt){
  return txt.replace(/\u00a0/g," ").split(/\r?\n/).map(l=>l.replace(/\s+/g," ").trim()).filter(Boolean);
}
function sh(cmd,args){ return execFileSync(cmd,args,{maxBuffer:64*1024*1024}).toString("utf8"); }

function parseAll(lines,dayNum){
  const res={dateLabel:"",day:-1,month:-1,mode:"",weekNote:"",groups:{}};
  const bells=bellsFor(dayNum);

  for(let i=0;i<Math.min(lines.length,25);i++){
    const L=lines[i];
    if(/ИЗМЕНЕН\w*|ЗАМЕН\w*|КОРРЕКТ\w*/i.test(L)) res.mode="changes";
    if(/РАСПИСАНИЕ\s+(УЧЕБНЫХ\s+)?ЗАНЯТИЙ\s+НА/i.test(L)) res.mode="full";
    const dm=new RegExp("(понедельник|вторник|сред\\w*|четверг|пятниц\\w*)[,\\s]+(\\d{1,2})\\s+"+MONTH_RE.source,"i").exec(L);
    if(dm){ res.day=+dm[2]; res.month=monthIdx(dm[3]); res.dateLabel=dm[1].toLowerCase()+", "+dm[2]+" "+dm[3].toLowerCase(); }
    else{
      const dm2=new RegExp("(\\d{1,2})\\s+"+MONTH_RE.source,"i").exec(L);
      if(dm2&&/расписан|изменен|замен|занят/i.test(L)){ res.day=+dm2[1]; res.month=monthIdx(dm2[2]); res.dateLabel=dm2[1]+" "+dm2[2].toLowerCase(); }
    }
    const wm=/(недел\w+\s[^.;]{0,30}звезд\w*)/i.exec(L); if(wm) res.weekNote=wm[1];
  }

  const lastBy={};
  const ensure=g=>{ if(!res.groups[g]) res.groups[g]=[]; return res.groups[g]; };

  function add(grp,pairs,body){
    body=body.replace(/\s+/g," ").trim().replace(/^[-–—\s]+/,"");
    if(!body) return;
    const cancelled=/не проводит|отмен/i.test(body);
    const teachers=body.match(/[А-ЯЁ][а-яё]{2,}\s+[А-ЯЁ]\.\s*[А-ЯЁ]\./g)||[];
    const roomM=/(\d{3}(?:[.,]\s*\d{3})*|с\/з|спорт\.?\s*зал|лаб\.?|акт\.?\s*зал)\s*$/i.exec(body);
    let subj=body;
    for(const t of teachers) subj=subj.replace(t," ");
    if(roomM) subj=subj.slice(0,subj.length-roomM[0].length);
    subj=subj.replace(/(\s*ДЗ\s*)|(дист)/gi," ").replace(/\s{2,}/g," ").replace(/^[-–—\s]+|[-–—\s]+$/g,"").trim();
    const arr=ensure(grp);
    for(const p of pairs){
      if(p<1||p>9) continue;
      const l={pair:p,subject:subj||body,teacher:teachers.join(", "),room:roomM?roomM[1].replace(/\s+/g,""):"",cancelled,raw:body};
      const ex=arr.find(x=>x.pair===p);
      if(ex){ if(ex.raw!==l.raw){ ex.subject+=" / "+l.subject; ex.raw+="; "+l.raw; } lastBy[grp]=ex; }
      else{ arr.push(l); lastBy[grp]=l; }
    }
  }

  function lessonLine(text,grp){
    for(let seg of text.split(";")){
      seg=seg.trim(); if(!seg) continue;
      let mm=/^(\d{1,2}(?:\s*[,и]\s*\d{1,2})*)\s*п\.?\s*[–—-]?\s*(.+)$/i.exec(seg);
      if(mm){ add(grp,(mm[1].match(/\d{1,2}/g)||[]).map(Number),mm[2]); continue; }
      mm=/^(\d{1,2})[.:](\d{2})(?:\s*[–—-]\s*\d{1,2}[.:]\d{2})?\s*[-–—]?\s*(.+)$/.exec(seg);
      if(mm){
        const t=parseInt(mm[1])*60+parseInt(mm[2]); let pair=0;
        for(let k=0;k<bells.length;k++) if(Math.abs(bells[k][0]-t)<=12){ pair=k+1; break; }
        if(pair) add(grp,[pair],mm[3]);
        else ensure(grp).push({pair:0,time:fmtMin(t),subject:mm[3],teacher:"",room:"",cancelled:false,raw:seg});
        continue;
      }
      const last=lastBy[grp];
      if(last&&seg.length>2&&seg.length<90&&!/группа|дисциплина|преподавател|недел|расписание занятий/i.test(seg)){
        last.subject+=" "+seg; last.raw+=" "+seg;
      }
    }
  }

  const pairAlone=/^(\d{1,2})\s*п\.\s*$/;

  if(lines.some(l=>pairAlone.test(l))){
    // колоночный формат: группа -> номера пар -> предметы -> преподаватели -> аудитории
    const gStart=/([А-ЯЁA-Zа-яё]{1,6}\s*[-–—]\s*\d{2,3})\s*(\d{1,2})\s*п\./;
    const gPract=/^([А-ЯЁA-Zа-яё]{1,6}\s*[-–—]\s*\d{2,3})\s+((?:Производственная|Учебная)\s+практика.*)$/i;
    const teacherRe=/^[>•\s]*[А-ЯЁ][а-яё]{2,}\s+[А-ЯЁ]\.\s*[А-ЯЁ]\./;
    const roomRe=/^(?:\d{3}(?:[.,]\s*\d{3})*|с\/з|-|спорт\.?\s*зал|акт\.?\s*зал|лаб\.?)\s*$/i;
    const starts=[];
    for(let i=0;i<lines.length;i++){
      let m=gStart.exec(lines[i]);
      if(m){ starts.push({i,g:normGroup(m[1]),pair:+m[2]}); continue; }
      m=gPract.exec(lines[i]);
      if(m) starts.push({i,g:normGroup(m[1]),pract:m[2]});
    }
    for(let k=0;k<starts.length;k++){
      const s=starts[k];
      const end=(k+1<starts.length)?starts[k+1].i:lines.length;
      const block=lines.slice(s.i+1,end);
      if(s.pract){
        let txt=s.pract;
        for(const l of block){ if(/^\(/.test(l)||/\d{2}\.\d{2}\.\d{4}/.test(l)) txt+=" "+l; else break; }
        ensure(s.g).push({pair:0,allDay:true,subject:txt,teacher:"",room:"",cancelled:false,raw:txt});
        continue;
      }
      const pairs=[s.pair],subjects=[],teachers=[],rooms=[];
      let phase="pairs";
      for(const l0 of block){
        const l=l0.trim(); if(!l) continue;
        if(phase==="pairs"){ const pm=pairAlone.exec(l); if(pm){ pairs.push(+pm[1]); continue; } phase="subjects"; }
        if(phase==="subjects"){
          if(teacherRe.test(l)) phase="teachers";
          else if(roomRe.test(l)&&subjects.length>=pairs.length) phase="rooms";
          else{ subjects.push(l); continue; }
        }
        if(phase==="teachers"){
          if(teacherRe.test(l)){ teachers.push(l.replace(/^[>•\s]+/,"")); continue; }
          phase="rooms";
        }
        if(phase==="rooms") rooms.push(l);
      }
      const n=pairs.length;
      const fit=a=>{ while(a.length>n){ a[a.length-2]+=" "+a[a.length-1]; a.pop(); } while(a.length<n)a.push(""); return a; };
      fit(subjects); fit(teachers); fit(rooms);
      for(let q=0;q<n;q++) add(s.g,[pairs[q]],(subjects[q]+" "+teachers[q]+" "+rooms[q]).trim());
    }
  } else {
    // строчный формат (pdftotext -layout)
    let cur=null,pending=null;
    const headRe=/^\s*(?:гр\.?|группа)?\s*([А-ЯЁA-Zа-яё]{1,6}\s*[-–—]\s*\d{2,3})\b/;
    for(const line of lines){
      if(/учебная дисциплина|фио преподавателя/i.test(line)&&!/^\d/.test(line)) continue;
      const g=headRe.exec(line);
      if(g){
        cur=normGroup(g[1]); ensure(cur); pending=null;
        const rest=line.slice(g[0].length).replace(/^\s*\([^)]*\)\s*/,"").trim();
        if(/^(производственная|учебная)\s+практика/i.test(rest)){
          const l={pair:0,allDay:true,subject:rest,teacher:"",room:"",cancelled:false,raw:rest};
          res.groups[cur].push(l); pending=l;
        } else if(rest) lessonLine(rest,cur);
      } else if(cur){
        if(pending&&(/^\(/.test(line)||/\d{2}\.\d{2}\.\d{4}/.test(line))){ pending.subject+=" "+line; pending.raw+=" "+line; continue; }
        pending=null;
        lessonLine(line,cur);
      }
    }
  }

  for(const g in res.groups){
    res.groups[g].sort((a,b)=>a.pair-b.pair);
    if(!res.groups[g].length) delete res.groups[g];
  }
  return res;
}

const old = fs.existsSync(OUT) ? JSON.parse(fs.readFileSync(OUT,"utf8")) : null;
const days = {};

for(const d of [1,2,3,4,5]){
  const file=FILES[d], url=BASE+DIR+file, tmp="/tmp/"+file;
  try{
    sh("curl",["-sSL","--max-time","120","--retry","3","--retry-delay","5","-A","Mozilla/5.0","-o",tmp,url]);
    const A=parseAll(clean(sh("pdftotext",["-layout","-enc","UTF-8",tmp,"-"])),d);
    const B=parseAll(clean(sh("pdftotext",["-enc","UTF-8",tmp,"-"])),d);
    const groups={};
    for(const k of new Set([...Object.keys(A.groups),...Object.keys(B.groups)])){
      const a=A.groups[k]||[], b=B.groups[k]||[];
      groups[k]= b.length>a.length ? b : a;
    }
    if(!Object.keys(groups).length) throw new Error("не распознано ни одной группы");
    const meta=(A.day>0?A:B);
    const total=Object.values(groups).reduce((s,a)=>s+a.length,0);
    days[d]={ok:true,file,dateLabel:meta.dateLabel,day:meta.day,month:meta.month,
             mode:meta.mode||A.mode||B.mode,weekNote:meta.weekNote,groups};
    console.log("День "+d+": групп "+Object.keys(groups).length+", пар "+total+", дата \""+meta.dateLabel+"\"");
  }catch(e){
    const prev=old&&old.days&&old.days[d];
    days[d]=prev?Object.assign({},prev,{kept:true}):{ok:false,file,error:String(e.message||e)};
    console.log("День "+d+": ОШИБКА "+e.message+(prev?" — оставил прошлые данные":""));
  }
}

const changed = !old || JSON.stringify(old.days)!==JSON.stringify(days);
fs.writeFileSync(OUT,JSON.stringify({generated:changed?new Date().toISOString():old.generated,days}));
console.log(changed?"JSON обновлён":"Без изменений");
