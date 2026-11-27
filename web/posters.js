(() => {
  "use strict";
  const WIDTH = 1080;
  const SANS = 'Arial, "PingFang SC", sans-serif';
  const SERIF = 'Georgia, "Songti SC", serif';
  const STYLE = {
    intake: {name:"国际门诊导览", src:"/assets/med-intake.jpg", rows:2},
    education: {name:"患者教育手册", rows:3},
    pathway: {name:"预约流程卡", rows:3},
    faq: {name:"门诊问答", rows:2},
    family: {name:"家属陪诊", src:"/assets/med-family.jpg", rows:2},
    referral: {name:"转诊协作", src:"/assets/med-referral.jpg", rows:2},
    checklist: {name:"就诊准备清单", rows:3}
  };
  function recommended(draft,brief) {
    const copy=draft.copyStyle || brief?.copyStyle || "";
    const map={patient_guide:"intake",appointment:"pathway",faq:"faq",family:"family",
      referral:"referral",checklist:"checklist",education:"education"};
    if (copy==="patient_guide" && (draft.length || brief?.length)==="deep") return "education";
    return map[copy] || (draft.channel==="linkedin" ? "referral" : "intake");
  }
  const CHANNEL = { instagram: "Instagram", linkedin: "LinkedIn", facebook: "Facebook" };
  const SAMPLE = {
    channel: "instagram", title: "What should you know before your first visit to China?",
    body: "First-time visitors can request a preparation checklist before travelling.",
    cta: "Ask the international desk how to start an appointment enquiry.", status: "pending"
  };
  const images = new Map();
  const crops = new WeakMap();
  const graphemes = typeof Intl.Segmenter === "function" ? new Intl.Segmenter(undefined, { granularity: "grapheme" }) : null;
  const chars = text => graphemes ? Array.from(graphemes.segment(text), part => part.segment) : [...text];

  function getImage(style) {
    if (!STYLE[style].src) return Promise.resolve(null);
    if (!images.has(style)) {
      const loaded = new Promise((resolve, reject) => {
        const image = new Image();
        image.onload = () => resolve(image);
        image.onerror = () => reject(new Error("底图载入失败。可重试该风格或切换无照片版式。"));
        image.src = STYLE[style].src;
      }).catch(error => { images.delete(style); throw error; });
      images.set(style, loaded);
    }
    return images.get(style);
  }

  function wrap(ctx, text, width) {
    const lines = [];
    for (const para of String(text).trim().split(/\n+/)) {
      let line = "";
      for (const token of para.trim().split(/\s+/u)) {
        if (!token) continue;
        const added = line ? line + " " + token : token;
        if (ctx.measureText(added).width <= width) { line = added; continue; }
        if (line) { lines.push(line); line = ""; }
        if (ctx.measureText(token).width <= width) { line = token; continue; }
        for (const char of chars(token)) {
          if (line && ctx.measureText(line + char).width > width) {
            lines.push(line); line = "";
          }
          line += char;
        }
      }
      if (line) lines.push(line);
    }
    return lines;
  }

  function block(ctx, { text, x, y, w, h, max, min, face = SANS, weight = 400,
                        ink = "#172e25", leading = 1.13, label }) {
    if (!text) return;
    for (let size = max; size >= min; size -= 1) {
      ctx.font = weight + " " + size + "px " + face;
      const lines = wrap(ctx, text, w);
      const step = size * leading;
      if (lines.length * step > h || lines.some(line => ctx.measureText(line).width > w)) continue;
      ctx.fillStyle = ink;
      ctx.textBaseline = "alphabetic";
      lines.forEach((line, index) => ctx.fillText(line, x, y + size * .88 + index * step));
      return;
    }
    throw new Error(label + "超出此版式的可读范围。请改用 4:5、切换风格、缩短或减少摘录，或返回编辑台缩短原稿并重新审核。");
  }

  function rect(ctx, color, x, y, w, h) {
    ctx.fillStyle = color; ctx.fillRect(x, y, w, h);
  }
  function line(ctx, color, x, y, ex, ey, width = 2) {
    ctx.beginPath(); ctx.strokeStyle = color; ctx.lineWidth = width;
    ctx.moveTo(x, y); ctx.lineTo(ex, ey); ctx.stroke();
  }
  function circle(ctx, color, x, y, r) {
    ctx.beginPath(); ctx.fillStyle = color; ctx.arc(x, y, r, 0, 2 * Math.PI); ctx.fill();
  }
  function cover(ctx, image, x, y, w, h, focusX = 0.5, focusY = 0.5) {
    const crop = crops.get(image);
    const scale = Math.max(w / image.width, h / image.height);
    const cutW = w / scale, cutH = h / scale;
    ctx.drawImage(image, (image.width - cutW) * (crop?.x ?? focusX), (image.height - cutH) * (crop?.y ?? focusY), cutW, cutH, x, y, w, h);
  }
  function caption(ctx, value, x, y, ink) {
    ctx.font = "600 21px " + SANS;
    ctx.fillStyle = ink; ctx.textBaseline = "alphabetic";
    ctx.fillText(value, x, y);
  }
  function institution(ctx,data,{x=60,y=39,w=957,h=58,max=32,ink="#183d3e"}={}) {
    block(ctx,{text:data.institution,x,y,w,h,max,min:19,leading:1.04,weight:600,ink,label:"机构名称"});
  }
  function title(ctx,data,props) {
    block(ctx,{text:data.title,weight:700,leading:1.06,min:32,ink:"#163f44",label:"标题",...props});
  }
  function noteRows(ctx,rows,{x,y,w,h,mark="rule",ink="#193d41",accent="#227c77",max=36,min=23,rule="#c7d9d2",fill=""}) {
    if (!rows.length) return;
    const rowH=h/rows.length;
    rows.forEach((text,i)=>{
      const top=y+i*rowH;
      const gap=mark==="plain" ? 0 : (mark==="step" ? 77 : 54);
      if (fill) rect(ctx,fill,x,top+4,w,rowH-10);
      if (mark==="rule") { rect(ctx,accent,x,top+12,6,Math.min(48,rowH*.39)); }
      if (mark==="step") {
        const cy=top+rowH*.45;
        if (i<rows.length-1) line(ctx,rule,x+23,cy,x+23,cy+rowH,5);
        circle(ctx,accent,x+23,cy,16);circle(ctx,"#fffdf7",x+23,cy,7);
      }
      if (mark==="check") {
        ctx.strokeStyle=accent;ctx.lineWidth=4;ctx.strokeRect(x+4,top+14,26,26);
      }
      if (mark==="dot") circle(ctx,accent,x+11,top+22,7);
      if (i>0 && mark!=="step") line(ctx,rule,x,top-2,x+w,top-2,2);
      block(ctx,{text,x:x+gap,y:top+9,w:w-gap-5,h:rowH-20,max,min,leading:1.14,ink,label:"所选正文摘录"});
    });
  }
  function imageCredit(ctx,data,right,bottom) {
    if (!data.illustrative) return;
    ctx.font="500 17px "+SANS;ctx.textBaseline="alphabetic";
    const label="Illustrative image",w=Math.ceil(ctx.measureText(label).width)+24;
    rect(ctx,"rgba(15,42,45,.83)",right-w,bottom-31,w,31);
    ctx.fillStyle="#ffffff";ctx.fillText(label,right-w+12,bottom-9);
  }
  function intake(ctx,h,data,image) {
    const dark="#084a50",bottom=Math.round(h*.47);
    rect(ctx,"#f7fbf7",0,0,WIDTH,h);
    cover(ctx,image,0,90,WIDTH,bottom-90,.5,.05);
    rect(ctx,dark,0,0,WIDTH,90);
    institution(ctx,data,{y:23,h:49,max:31,ink:"#f6fcf2"});
    imageCredit(ctx,data,WIDTH,bottom-12);
    rect(ctx,"#8dd6c6",0,bottom-12,WIDTH,12);
    const titleY=bottom+60, rowY=data.lines.length?Math.round(h*.75):h-43;
    caption(ctx,"INTERNATIONAL PATIENT DESK",60,bottom+41,"#28615f");
    title(ctx,data,{x:56,y:titleY,w:965,h:rowY-titleY-18,max:78,min:31});
    if (data.lines.length) {
      line(ctx,"#a8cabc",59,rowY-7,1020,rowY-7);
      noteRows(ctx,data.lines,{x:61,y:rowY+1,w:954,h:h-rowY-55,mark:"rule",max:33,min:21});
    }
  }
  function education(ctx,h,data) {
    rect(ctx,"#144264",0,0,WIDTH,h);
    rect(ctx,"#9ebdb6",90,30,948,h-66);rect(ctx,"#e2d6ba",78,21,950,h-59);
    rect(ctx,"#fcf7e8",62,10,947,h-55);rect(ctx,"#c2b79e",66,10,7,h-55);
    institution(ctx,data,{x:111,y:42,w:839,h:57,ink:"#243d4b"});
    line(ctx,"#b7b7a6",110,110,956,110);
    // Bookplate and marginal tabs make this a patient-information booklet.
    caption(ctx,"PATIENT EDUCATION",113,167,"#355b68");
    for (let i=0;i<3;i++) rect(ctx,["#65a7a5","#e7ae73","#89a7b8"][i],1007,194+i*68,35,52);
    const rowY=data.lines.length ? Math.round(h*.49):h-96;
    title(ctx,data,{x:110,y:200,w:833,h:rowY-221,max:86,min:34,face:SERIF,weight:500,ink:"#193c4c"});
    if (data.lines.length) {
      rect(ctx,"#426b76",112,rowY,84,6);
      noteRows(ctx,data.lines,{x:112,y:rowY+29,w:826,h:h-rowY-100,mark:"dot",accent:"#bd7452",ink:"#284452",max:36});
    }
  }
  function pathway(ctx,h,data) {
    rect(ctx,"#eff6f1",0,0,WIDTH,h);
    const band=data.lines.length ? Math.round(h*.41) : h-72;
    rect(ctx,"#066763",0,0,WIDTH,band);
    institution(ctx,data,{ink:"#f5fff3"});
    line(ctx,"#5ea49a",60,104,1020,104);
    caption(ctx,"APPOINTMENT INFORMATION",60,152,"#c0efe0");
    title(ctx,data,{x:57,y:186,w:965,h:band-208,max:79,min:33,ink:"#fffdf2"});
    // Wayfinding nodes follow the source order without assigning times or clinical stages.
    if (data.lines.length) {
      noteRows(ctx,data.lines,{x:69,y:band+52,w:940,h:h-band-122,mark:"step",accent:"#087571",
        rule:"#89c2b1",ink:"#114a49",max:41,min:24});
    }
  }
  function faq(ctx,h,data) {
    const purple="#393960",paper="#f5f3fb";
    rect(ctx,paper,0,0,WIDTH,h);
    institution(ctx,data,{ink:purple});
    caption(ctx,"OUTPATIENT Q&A",61,130,"#625976");
    const boxY=160, boxH=data.lines.length?Math.round(h*.36):Math.round(h*.57);
    rect(ctx,purple,51,boxY,978,boxH);
    ctx.fillStyle=purple;ctx.beginPath();ctx.moveTo(96,boxY+boxH-1);ctx.lineTo(142,boxY+boxH-1);ctx.lineTo(96,boxY+boxH+33);ctx.fill();
    ctx.font="700 75px "+SERIF;ctx.fillStyle="#beb6e0";ctx.fillText("?",82,boxY+88);
    title(ctx,data,{x:151,y:boxY+40,w:824,h:boxH-77,max:75,min:33,ink:"#fffcf7"});
    if (data.lines.length) {
      const start=boxY+boxH+61,rowH=(h-start-60)/data.lines.length;
      data.lines.forEach((text,i)=>{
        const y=start+i*rowH;
        rect(ctx,i%2?"#e8e7f1":"#dfe8de",119,y,907,rowH-14);
        circle(ctx,i%2?"#9690b4":"#6e9a89",79,y+31,14);
        block(ctx,{text,x:147,y:y+17,w:850,h:rowH-41,max:35,min:23,ink:"#303d43",label:"所选正文摘录"});
      });
    }
  }
  function family(ctx,h,data,image) {
    const pink="#f5e6db",ink="#593a3a";
    rect(ctx,pink,0,0,WIDTH,h);
    institution(ctx,data,{ink});
    caption(ctx,"FOR FAMILIES & COMPANIONS",60,142,"#835d4d");
    const photoTop=Math.round(h*.405),photoH=Math.round(h*(data.lines.length ? .29 : .48));
    title(ctx,data,{x:56,y:170,w:963,h:photoTop-184,max:77,min:33,face:SERIF,weight:500,ink});
    ctx.save();ctx.beginPath();ctx.roundRect(58,photoTop,964,photoH,[62,8,62,8]);ctx.clip();
    cover(ctx,image,58,photoTop,964,photoH,.54,.055);
    imageCredit(ctx,data,979,photoTop+photoH-9);ctx.restore();
    if (data.lines.length) {
      const start=photoTop+photoH+32;
      noteRows(ctx,data.lines,{x:62,y:start,w:951,h:h-start-62,mark:"rule",accent:"#ad6853",
        rule:"#ccb3a3",ink,max:34,min:22});
    }
  }
  function referral(ctx,h,data,image) {
    const dark="#163958",blue="#284f6e",sep=Math.round(h*.62);
    rect(ctx,"#f0f4f5",0,0,WIDTH,h);
    rect(ctx,dark,0,0,WIDTH,107);
    institution(ctx,data,{y:27,ink:"#f5fafb"});
    rect(ctx,blue,0,107,WIDTH,sep-107);
    cover(ctx,image,593,107,487,sep-107,.55);
    imageCredit(ctx,data,WIDTH,sep);
    rect(ctx,"#83b5b5",581,107,12,sep-107);
    caption(ctx,"REFERRAL COORDINATION",49,168,"#bfe3db");
    title(ctx,data,{x:48,y:203,w:500,h:sep-229,max:70,min:30,ink:"#f7fbef"});
    if (data.lines.length) {
      const start=sep+39;
      noteRows(ctx,data.lines,{x:63,y:start,w:953,h:h-start-60,mark:"rule",accent:"#347f87",
        rule:"#c1ced3",ink:dark,max:37,min:22});
    }
  }
  function checklist(ctx,h,data) {
    const dark="#274f47";rect(ctx,"#a6c5b7",0,0,WIDTH,h);
    rect(ctx,"#6b9183",48,56,990,h-90);rect(ctx,"#fbfaf0",37,47,990,h-91);
    institution(ctx,data,{x:84,y:108,w:906,h:64,ink:dark});
    rect(ctx,"#45685f",407,20,266,54);rect(ctx,"#d9e4d8",429,26,222,26);
    caption(ctx,"VISIT PREPARATION CHECKLIST",84,221,"#39756d");
    const rowY=data.lines.length?Math.round(h*.48):h-93;
    title(ctx,data,{x:80,y:255,w:894,h:rowY-277,max:81,min:31,ink:dark});
    if (data.lines.length) {
      line(ctx,"#779d8e",83,rowY,972,rowY,3);
      noteRows(ctx,data.lines,{x:84,y:rowY+24,w:882,h:h-rowY-106,mark:"check",
        accent:"#2b766b",rule:"#d1d8c7",ink:dark,max:38,min:23});
    }
  }
  function proofMark(ctx, h) {
    ctx.save();
    const text="REVIEW PROOF  /  审核样张";
    ctx.font="700 25px "+SANS;
    const w=Math.ceil(ctx.measureText(text).width)+64, y=h-48;
    ctx.fillStyle="#783a2c";ctx.beginPath();ctx.moveTo(WIDTH-w,y);
    ctx.lineTo(WIDTH,y);ctx.lineTo(WIDTH,h);ctx.lineTo(WIDTH-w+18,h);ctx.closePath();ctx.fill();
    rect(ctx,"#e6a176",WIDTH-w+29,y+13,3,22);
    ctx.fillStyle="#fff9e9";ctx.textBaseline="alphabetic";ctx.fillText(text,WIDTH-w+43,y+33);ctx.restore();
  }
  function render(canvas, style, h, data, image, proof) {
    canvas.width = WIDTH; canvas.height = h;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("当前浏览器无法建立海报画布。");
    ({intake,education,pathway,faq,family,referral,checklist})[style](ctx,h,data,image);
    if (proof) proofMark(ctx,h);
  }
  function miniature(canvas,style,image) {
    const template=document.createElement("canvas");
    render(template,style,1080,{institution:"International patient desk",title:"Preparing for a visit",lines:["Appointment information","What to bring"]},image,false);
    canvas.width=196;canvas.height=160;
    const ctx=canvas.getContext("2d");
    ctx.drawImage(template,0,0,1080,1080,0,0,196,160);
  }
  function sameDraft(a,b) {
    return Boolean(a && b && ["channel","version","title","body","cta","status"].every(k => a[k]===b[k]));
  }
  const sentenceParser = typeof Intl.Segmenter==="function" ? new Intl.Segmenter("en",{granularity:"sentence"}) : null;
  const sentenceEnd = /[.!?。！？…]["'”’）)\]]*$/u;
  function paragraphs(draft) {
    return String(draft.body||"").split(/\n+/u).map(s=>s.replace(/^\s*[•–—-]\s+/u,"").trim()).filter(Boolean);
  }
  function sentences(row) {
    const pieces=sentenceParser ? Array.from(sentenceParser.segment(row),p=>p.segment)
      : row.match(/[^.!?。！？]+(?:[.!?。！？]+["'”’）)\]]*|$)\s*/gu) || [row];
    const out=[];
    for (const part of pieces) {
      const previous=out[out.length-1];
      if (previous && /\b(?:Dr|Mr|Mrs|Ms|Prof|St|e\.g|i\.e)\.\s*$/iu.test(previous)) out[out.length-1]+=part;
      else out.push(part);
    }
    return out.map(s=>s.trim()).filter(Boolean);
  }
  function headlineChoices(draft) {
    const title=(draft.title||"").trim(), options=[];
    if (title) options.push({id:"original",value:title,note:"沿用渠道标题"});
    const source=[...new Set(paragraphs(draft).flatMap(sentences))].filter(s=>s!==title);
    const first=source.find(s=>sentenceEnd.test(s))||source[0];
    const ordered=first ? [first,...source.filter(s=>s!==first)] : [];
    ordered.forEach((value,i)=>options.push({id:"s"+i,value,
      note:i===0 ? (sentenceEnd.test(value)?"沿用正文首句":"沿用正文首行") : "沿用正文原句"}));
    return options;
  }
  function matchText(value) {
    return value.toLowerCase().trim().replace(/[’‘]/gu,"'").replace(/travelling/gu,"traveling")
      .replace(/enquir/gu,"inquir").replace(/[.?!。！？]+$/gu,"").replace(/\s+/gu," ");
  }
  function choices(draft,headline="",facts=[]) {
    const options=[{id:"none",name:"不选",value:""}],seen=new Set();
    const reference=new Map(facts.filter(f=>typeof f.en==="string").map(f=>[matchText(f.en),f.id]));
    const heading=matchText(headline);
    const matches=value=>heading && (matchText(value)===heading || sentences(value).some(piece=>matchText(piece)===heading));
    function add(id,name,value,rank) {
      if (!value || seen.has(value) || matches(value)) return;
      const fact=reference.get(matchText(value));
      options.push({id,name:fact ? "事实 "+fact : name,value,rank:fact ? 0 : rank});
      seen.add(value);
    }
    paragraphs(draft).forEach((row,i)=>{
      const list=sentences(row);
      list.forEach((value,j)=>add("p"+i+"s"+j,"正文原句 "+(i+1)+(list.length>1?"."+(j+1):""),value,i?1:2));
      if (list.length>1) add("p"+i,"正文整段 "+(i+1),row,4);
    });
    add("cta","行动号召",(draft.cta||"").trim(),3);
    return options;
  }
  function independent(a,b) {
    const x=matchText(a),y=matchText(b);
    return !x.includes(y) && !y.includes(x);
  }
  function defaults(records,limit,style) {
    const ranked=records.filter(r=>r.value).slice().sort((a,b)=>a.rank-b.rank);
    const selected=[];
    for (const row of ranked) {
      if (selected.length===limit) break;
      if (selected.every(r=>independent(r.value,row.value))) selected.push(row);
    }
    if (style==="family" && limit>1) {
      const cta=records.find(r=>r.id==="cta");
      if (cta && selected.length && independent(selected[0].value,cta.value)) selected[1]=cta;
    }
    return selected.map(r=>r.id);
  }
  function el(tag,cls,value) {
    const node=document.createElement(tag);
    if (cls) node.className=cls;
    if (value!==undefined) node.textContent=value;
    return node;
  }
  function select(id,label,items,current) {
    const wrapper=el("div","pw-field"), caption=el("label","pw-field-label",label), input=el("select");
    caption.htmlFor=id;input.id=id;
    items.forEach(item=>input.append(new Option(item.name,item.id)));
    input.value=current;
    wrapper.append(caption,input);
    return {wrapper,input};
  }
  function status(context, draft, channel) {
    if (!context.run) return "示例画布，可保存带水印的样张。";
    if (context.dirty) return "编辑台有未保存的改稿。保存并重新审核后可下载正式图。";
    if (draft.status==="rejected") return "当前渠道稿已退回，可保存带水印的样张。";
    if (draft.status!=="approved") return "当前渠道稿待审核，可保存带水印的样张。";
    const current=context.run.drafts?.find(d=>d.channel===channel);
    if (!sameDraft(current,draft)) return "使用的是修改中的版本。请保存并审核后再下载正式图。";
    return "";
  }
  function download(canvas, filename) {
    return new Promise((resolve,reject)=>{
      canvas.toBlob(blob=>{
        if (!blob) { reject(new Error("PNG 生成失败，请重试。"));return; }
        const url=URL.createObjectURL(blob),a=el("a");
        a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();
        setTimeout(()=>URL.revokeObjectURL(url),15000);
        resolve();
      },"image/png");
    });
  }
  let active;
  function open(input={}) {
    if (active?.open) active.close();
    const opener=document.activeElement;
    const context={...input}, run=context.run;
    const fallback=context.draft || run?.drafts?.[0] || SAMPLE;
    const initial=context.channel || fallback.channel;
    let channel=initial;
    let draft=channel===fallback.channel ? fallback : run?.drafts?.find(d=>d.channel===channel)||fallback;
    let style=recommended(draft,run?.brief || context.brief),h=1080,titleId="",detailIds=[],revision=0,saving=false,rendered=false,stale="";
    const localImages = {};
    let uploadSerial = 0, loadingPhoto = false, checkedComposition = "";
    const dialog=el("dialog","poster-workshop");
    active=dialog;dialog.setAttribute("aria-labelledby","pw-heading");
    const header=el("div","pw-header"),head=el("div");
    const heading=el("h2","","海报工作室");heading.id="pw-heading"; head.append(heading);
    const sub=el("p","",run ? "用当前渠道稿制作社媒配图" : "虚构机构示例 · 可切换风格和尺寸");
    head.append(sub);
    const close=el("button","pw-close","×");close.type="button";close.setAttribute("aria-label","关闭海报工作室");
    close.onclick=()=>dialog.close();header.append(head,close);
    const body=el("div","pw-body"),stage=el("section","pw-preview"), stageTop=el("div","pw-stage-top");
    const channelText=el("strong"),sizeText=el("b");stageTop.append(channelText,sizeText);
    const mat=el("div","pw-canvas-wrap"),canvas=el("canvas","pw-canvas");
    canvas.setAttribute("role","img");mat.append(canvas);
    const foot=el("div","pw-footline");stage.append(stageTop,mat,foot);
    const controls=el("section","pw-controls");
    const drafts=run?.drafts?.length ? run.drafts : [draft];
    if (drafts.length>1) {
      const channelSelect=select("pw-channel","渠道稿件",drafts.map(d=>({id:d.channel,name:CHANNEL[d.channel]||d.channel})),channel);
      controls.append(channelSelect.wrapper);
      channelSelect.input.onchange=()=>{
        channel=channelSelect.input.value;
        const local=live(channel);
        draft=(local.channel===channel && local.draft) || drafts.find(d=>d.channel===channel);
        titleId="";stale="";style=recommended(draft,run?.brief || context.brief);updateHeadline();updateDetails(true);draw();
      };
    }
    function group(label,cls) {
      const set=el("fieldset"),legend=el("legend","",label),items=el("div",cls);
      set.append(legend,items);controls.append(set);return items;
    }
    const styles=group("医疗海报版式","pw-styles");
    const styleHint=el("p","pw-source-note");styles.parentElement.append(styleHint);
    const styleButtons={};
    Object.keys(STYLE).forEach(id=>{
      const button=el("button","pw-style"),thumbnail=el("canvas");
      thumbnail.setAttribute("aria-hidden","true");
      button.type="button";button.append(thumbnail,el("small","",STYLE[id].name));styles.append(button);styleButtons[id]=button;
      getImage(id).then(img=>miniature(thumbnail,id,img)).catch(()=>{});
      button.dataset.style=id;
      button.onclick=()=>{if(style!==id) {style=id;updateDetails(true);} draw();};
    });
    const assets=el("div","pw-assets"), assetRow=el("div","pw-assets-row"), picker=el("input");
    picker.id="pw-upload";picker.type="file";picker.accept="image/jpeg,image/png,image/webp";
    const pick=el("button","pw-pick","替换本地配图");pick.type="button";pick.onclick=()=>picker.click();
    const restore=el("button","pw-restore","恢复原底图");restore.type="button";restore.id="pw-restore";
    const assetNote=el("p","pw-asset-note");assetNote.id="pw-asset-note";
    pick.setAttribute("aria-describedby",assetNote.id);
    picker.hidden=true;assetRow.append(pick,restore,picker);
    const position=el("div","pw-position"), cropInputs={};
    for (const [axis,name] of [["x","水平取景"],["y","垂直取景"]]) {
      const label=el("label","",name), slider=el("input");
      slider.type="range";slider.min="0";slider.max="100";slider.value="50";slider.id="pw-crop-"+axis;label.htmlFor=slider.id;
      slider.oninput=()=>{const photo=localImages[style];if (photo) {crops.get(photo.image)[axis]=Number(slider.value)/100;draw();}};
      cropInputs[axis]=slider;position.append(label,slider);
    }
    const checkLine=el("label","pw-asset-check"),assetCheck=el("input");
    assetCheck.type="checkbox";assetCheck.id="pw-asset-reviewed";
    checkLine.htmlFor=assetCheck.id;checkLine.append(assetCheck,document.createTextNode("已核对这张配图可对外使用"));
    assets.append(assetRow,position,assetNote,checkLine);controls.append(assets);
    function compositionKey() {
      const photo=localImages[style];if (!photo) return "";
      const crop=crops.get(photo.image);
      return JSON.stringify([run?.runId,channel,draft.version,style,h,titleId,detailIds,crop.x,crop.y,photo.id]);
    }
    assetCheck.onchange=()=>{checkedComposition=assetCheck.checked ? compositionKey() : "";draw();};
    function assetControls() {
      const photo=localImages[style];
      assets.hidden=!STYLE[style].src;restore.hidden=!photo;position.hidden=!photo;checkLine.hidden=!photo;
      assetCheck.disabled=Boolean(stale || status(live(channel),draft,channel));
      assetCheck.checked=Boolean(photo && checkedComposition===compositionKey());
      assetNote.textContent=photo ? photo.name+" · 本地处理，素材确认仅对本次构图生效。" : "示意配图，可替换机构实拍。JPG、PNG、WebP 均在本机处理。";
      if (photo) for (const axis of ["x","y"]) cropInputs[axis].value=String(Math.round(crops.get(photo.image)[axis]*100));
    }
    restore.onclick=()=>{
      checkedComposition="";uploadSerial++;loadingPhoto=false;delete localImages[style];picker.value="";draw();
      const target=style;
      getImage(target).then(img=>miniature(styleButtons[target].querySelector("canvas"),target,img)).catch(()=>{});
    };
    picker.onchange=async()=>{
      const file=picker.files?.[0],target=style;
      if (!file) return;
      picker.value="";
      if (!["image/jpeg","image/png","image/webp"].includes(file.type)) {report.textContent="请选择 JPG、PNG 或 WebP 图片。";return;}
      const request=++uploadSerial; loadingPhoto=true;revision++;syncButtons();
      const blobURL=URL.createObjectURL(file);
      try {
        const image=new Image();
        image.src=blobURL;await image.decode();
        if (!image.naturalWidth || !image.naturalHeight) throw new Error();
        if (!dialog.open || request!==uploadSerial) return;
        checkedComposition="";crops.set(image,{x:.5,y:.5});localImages[target]={image,name:file.name,id:request};
        miniature(styleButtons[target].querySelector("canvas"),target,image);
        await draw();
      } catch {
        if (request===uploadSerial) {await draw();report.textContent="图片无法解码。请选择有效的 JPG、PNG 或 WebP 文件。";}
      } finally {
        URL.revokeObjectURL(blobURL);
        if (request===uploadSerial) {loadingPhoto=false;syncButtons();}
      }
    };
    function artwork() {return localImages[style]?.image || getImage(style);}
    function live(target) {
      if (typeof context.getContext==="function") return context.getContext(target) || context;
      if (target===initial) return context;
      return {...context,channel:target,draft:run?.drafts?.find(d=>d.channel===target)};
    }
    function watermarkReason() {
      const current=live(channel);
      return stale || status(current,draft,channel) || (localImages[style] && checkedComposition!==compositionKey() ? "请核对所选配图的使用权与画面内容。勾选确认后可下载文案与配图的本次组合。" : "");
    }
    const sizes=group("尺寸","pw-ratios"),sizeButtons={};
    [[1080,"1:1 方形"],[1350,"4:5 竖版"]].forEach(([size,label])=>{
      const btn=el("button","",label);btn.type="button";btn.dataset.height=String(size);sizes.append(btn);sizeButtons[size]=btn;
      btn.onclick=()=>{h=size;draw();};
    });
    const titlePicker=select("pw-title-choice","海报主标题",[],""),sourceNote=el("p","pw-source-note");
    titlePicker.wrapper.append(sourceNote);controls.append(titlePicker.wrapper);
    let titleOptions=[];
    function updateHeadline() {
      titleOptions=headlineChoices(draft);
      if (!titleOptions.some(o=>o.id===titleId)) titleId=titleOptions[0]?.id || "";
      titlePicker.input.replaceChildren(...titleOptions.map(o=>new Option(o.value,o.id)));
      titlePicker.input.value=titleId;
      titlePicker.input.disabled=titleOptions.length<2;
      sourceNote.textContent=titleOptions.find(o=>o.id===titleId)?.note || "原稿没有可用的标题或正文。";
    }
    function headline() {return titleOptions.find(o=>o.id===titleId)?.value || "";}
    titlePicker.input.onchange=()=>{
      titleId=titlePicker.input.value;updateHeadline();updateDetails(true);draw();
    };
    updateHeadline();
    const excerpts=el("div","pw-excerpts"),help=el("ol","pw-content"),editors=[];
    excerpts.append(el("strong","pw-field-label","随图原文摘录"));
    for (let n=0;n<3;n++) {
      const editor=select(n ? "pw-detail-"+(n+1) : "pw-detail","第 "+(n+1)+" 条",[],"");
      editor.input.dataset.excerpt=String(n+1);
      editor.input.onchange=()=>{detailIds[n]=editor.input.value;updateDetails(false);draw();};
      editors.push(editor);excerpts.append(editor.wrapper);
    }
    controls.append(excerpts,help);
    let records=[];
    function updateDetails(reset=false) {
      records=choices(draft,headline(),run?.facts || context.facts || []);
      const count=STYLE[style].rows;
      if (reset) detailIds=defaults(records,count,style);
      detailIds=Array.from({length:count},(_,i)=>detailIds[i] || "none");
      editors.forEach((editor,i)=>{
        editor.wrapper.hidden=i>=count;
        const selected=records.filter(r=>r.value && detailIds.some((id,k)=>i!==k && id===r.id));
        const available=records.filter(r=>!r.value || selected.every(v=>independent(v.value,r.value)));
        editor.input.replaceChildren(...available.map(r=>new Option(r.value ? r.name+" · "+r.value : r.name,r.id)));
        editor.input.value=available.some(r=>r.id===detailIds[i]) ? detailIds[i] : "none";
        if (i<count) detailIds[i]=editor.input.value;
      });
    }
    updateDetails(true);
    controls.append(el("hr","pw-divider"));
    const eligibility=el("p","pw-eligibility"), report=el("p","pw-report");
    eligibility.setAttribute("role","status");report.setAttribute("role","status");
    const actions=el("div","pw-actions"),published=el("button","pw-official","下载正式 PNG"),proof=el("button","pw-proof","下载审核样张");
    published.type="button";proof.type="button";actions.append(published,proof);
    controls.append(eligibility,report,actions);body.append(stage,controls);dialog.append(header,body);
    document.body.append(dialog);dialog.showModal();
    dialog.addEventListener("close",()=>{dialog.remove();if(active===dialog) active=null;if(opener?.isConnected) opener.focus();});
    function selected() {
      const lines=detailIds.map(id=>records.find(o=>o.id===id)?.value).filter(Boolean);
      return {institution:run?.brief?.institutionEn || context.brief?.institutionEn || "Clearbay International Medical Centre",
        title:headline(), lines, illustrative:Boolean(STYLE[style].src && !localImages[style])};
    }
    function syncButtons() {
      const reason=watermarkReason();
      eligibility.textContent=reason || (localImages[style] ? "本次配图已由操作者确认。下载时将复核已批准的文案版本。" : "当前版本已批准。下载正式图时将复核服务器上的最新稿。");
      foot.textContent=reason ? "审核样张 · 带水印" : "正式稿预览 · 已批准";
      published.disabled=saving || loadingPhoto || !rendered || Boolean(reason);
      proof.disabled=saving || loadingPhoto || !rendered;
    }
    async function draw() {
      const stamp=++revision;
      rendered=false;report.textContent="";
      Object.entries(styleButtons).forEach(([key,btn])=>btn.setAttribute("aria-pressed",String(key===style)));
      Object.entries(sizeButtons).forEach(([key,btn])=>btn.setAttribute("aria-pressed",String(Number(key)===h)));
      assetControls();
      const data=selected(), reason=watermarkReason();
      help.replaceChildren(...data.lines.map(text=>el("li","",text)));
      const suggested=recommended(draft,run?.brief || context.brief);
      styleHint.textContent="当前稿件推荐 · "+STYLE[suggested].name;
      
      channelText.textContent=CHANNEL[channel] || channel;
      sizeText.textContent=WIDTH+" × "+h+" px";
      canvas.style.setProperty("--poster-w",h===1080 ? "510px":"420px");
      canvas.style.setProperty("--poster-ratio",String(WIDTH/h));
      canvas.setAttribute("aria-label",STYLE[style].name+"海报："+data.title+" "+data.lines.join(" "));
      syncButtons();
      try {
        const img=await artwork();
        if (stamp!==revision || !dialog.open) return;
        if (!data.title.trim()) throw new Error("原稿没有可用标题或正文。请在编辑台补充内容后重试。");
        render(canvas,style,h,data,img,Boolean(reason));rendered=true;
      } catch (error) {
        if (stamp!==revision) return;
        // An invalid layout must not leave behind an exportable partial page.
        canvas.width=WIDTH;canvas.height=h;
        const ctx=canvas.getContext("2d");
        if (ctx) {
          rect(ctx,"#eeeae0",0,0,WIDTH,h);
          block(ctx,{text:"请调整海报版式",x:95,y:h*.40,w:890,h:150,max:62,min:28,ink:"#394e41",label:"提示"});
          block(ctx,{text:error.message,x:95,y:h*.53,w:880,h:310,max:32,min:20,ink:"#566957",label:"提示"});
        }
        report.textContent=error.message || "海报载入失败，请重试。";
      }
      syncButtons();
    }
    async function save(official) {
      if (!rendered || saving || loadingPhoto) return;
      const original=revision;
      saving=true;report.textContent=official ? "正在复核稿件版本…" : "正在生成带水印样张…";syncButtons();
      try {
        if (official) {
          const current=live(channel);
          const localDraft=(current.channel===channel && current.draft) || current.run?.drafts?.find(d=>d.channel===channel);
          if (current.dirty || current.run?.runId!==run?.runId || !sameDraft(localDraft,draft) || watermarkReason()) {
            throw new Error("编辑内容已变化，请返回编辑台核对、保存并重新审核。");
          }
          const response=await fetch("/api/runs/"+encodeURIComponent(run.runId),{cache:"no-store"});
          if (!response.ok) throw new Error("暂时无法核对最新稿件，正式图尚未导出。");
          const latest=await response.json();
          const verified=latest.drafts?.find(d=>d.channel===channel);
          if (!sameDraft(verified,draft) || verified?.status!=="approved" ||
              latest.brief?.institutionEn!==run.brief?.institutionEn) {
            stale="稿件版本或审核状态已变化，请返回编辑台重新打开最新稿。";
            await draw();throw new Error(stale);
          }
        }
        if (original!==revision || !dialog.open) throw new Error("海报选项已变化，请重新下载。");
        const img=await artwork();
        if (original!==revision || !dialog.open) throw new Error("海报选项已变化，请重新下载。");
        const file=el("canvas");
        render(file,style,h,selected(),img,!official);
        const version=draft.version ? "-v"+draft.version : "";
        const prefix=run?.runId ? run.runId.slice(0,10)+"-" : "sample-";
        await download(file,"medatlas-"+prefix+channel+version+"-"+style+"-"+WIDTH+"x"+h+(official?"":"-proof")+".png");
        report.textContent=official ? "已生成正式 PNG。" : "已生成带审核水印的 PNG。";
      } catch (error) {report.textContent=error.message || "下载失败，请重试。";}
      finally {saving=false;syncButtons();}
    }
    published.onclick=()=>save(true);proof.onclick=()=>save(false);draw();
  }
  window.MedAtlasPosters={open};
})();
