import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const root = process.cwd();
const csvPath = process.argv[2] || path.join(root, "data", "processed", "oracle_job_openings.csv");
const outPath = process.argv[3] || path.join(root, "output", "layoff_vs_hiring_investigation.xlsx");
const config = JSON.parse(await fs.readFile(path.join(root, "config", "job_family_keywords.json"), "utf8"));
const events = JSON.parse(await fs.readFile(path.join(root, "config", "oracle_layoff_events.json"), "utf8"));
const metadata = JSON.parse(await fs.readFile(csvPath.replace(/\.csv$/i, ".metadata.json"), "utf8"));

function parseCSV(text) {
  const rows=[]; let row=[], cell="", quoted=false;
  for (let i=0;i<text.length;i++) { const c=text[i];
    if (quoted) { if(c==='"' && text[i+1]==='"'){cell+='"';i++;} else if(c==='"'){quoted=false;} else cell+=c; }
    else if(c==='"') quoted=true; else if(c===','){row.push(cell);cell="";} else if(c==='\n'){row.push(cell.replace(/\r$/, ""));rows.push(row);row=[];cell="";} else cell+=c;
  }
  if(cell.length||row.length){row.push(cell);rows.push(row);} const headers=rows.shift()||[];
  return rows.filter(r=>r.some(Boolean)).map(r=>Object.fromEntries(headers.map((h,i)=>[h,r[i]??""])));
}
const jobs=parseCSV((await fs.readFile(csvPath,"utf8")).replace(/^\uFEFF/,""));
const lastUpdated=new Date((metadata.collection_date_utc||"2026-08-17").slice(0,10)+"T00:00:00Z");
const asDate=v=>v?new Date(v+"T00:00:00Z"):null;
const asDateTime=v=>v?new Date(v):null;
const countBy=(rows,key)=>rows.reduce((m,j)=>(m.set(j[key]||"Unknown",(m.get(j[key]||"Unknown")||0)+1),m),new Map());
const top=(rows,key,n=3)=>[...countBy(rows,key)].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])).slice(0,n).map(([k,v])=>`${k} (${v})`).join("; ");
const q=s=>`"${String(s).replaceAll('"','""')}"`;
const jobLast=jobs.length+1, eventLast=events.length+1;
const wb=Workbook.create();
const summary=wb.worksheets.add("COMPANY_SUMMARY");
const layoffs=wb.worksheets.add("LAYOFF_EVENTS");
const openings=wb.worksheets.add("JOB_OPENINGS");
const overlap=wb.worksheets.add("LAYOFF_HIRING_OVERLAP");
const timeline=wb.worksheets.add("LAYOFF_TIMELINE");
const log=wb.worksheets.add("DATA_COLLECTION_LOG");
const mapping=wb.worksheets.add("FUNCTION_MAPPING");
const sheets=[summary,layoffs,openings,overlap,timeline,log,mapping];
for(const s of sheets){s.showGridLines=false;s.freezePanes.freezeRows(1);}

const eventHeaders=["Event ID","Company","Event Type","Report / Announcement Date","WARN Notice Date","Effective Date","Disclosure Date","Employees Affected","Count Type","Functions / Teams Affected","Business Unit","Location / City","State","Country","Reason / Context","Source Name","Source URL","Source Type","Evidence Confidence","Notes"];
const eventRows=events.map(e=>eventHeaders.map(h=>["Report / Announcement Date","WARN Notice Date","Effective Date","Disclosure Date"].includes(h)?asDate(e[h]):e[h]));
layoffs.getRangeByIndexes(0,0,eventRows.length+1,eventHeaders.length).values=[eventHeaders,...eventRows];

const jobHeaders=["Company","Job Title","Job ID","Job Family","Sub-Function","Business Unit / Product Area","Location","City","Country","Experience Level","Employment Type","Skills/Keywords","AI Related","Cloud Related","Engineering Related","Date Posted","Posted Timestamp (UTC)","Posting Age (Days)","Posting Age Band","Job URL","Collection Date","Job Status"];
const jobRows=jobs.map(j=>jobHeaders.map(h=>h==="Date Posted"||h==="Collection Date"?(j[h]?asDate(j[h]):null):h==="Posted Timestamp (UTC)"?(j[h]?asDateTime(j[h]):null):h==="Posting Age (Days)"||h==="Posting Age Band"?null:j[h]));
openings.getRangeByIndexes(0,0,jobRows.length+1,jobHeaders.length).values=[jobHeaders,...jobRows];
openings.getRange("R2").formulas=[["=IF(OR(P2=\"\",U2=\"\"),\"\",MAX(0,U2-P2))"]]; openings.getRange(`R2:R${jobLast}`).fillDown();
openings.getRange("S2").formulas=[["=IF(OR(P2=\"\",U2=\"\"),\"Unknown\",IF(R2<=7,\"0–7\",IF(R2<=30,\"8–30\",IF(R2<=60,\"31–60\",\"60+\"))))"]]; openings.getRange(`S2:S${jobLast}`).fillDown();

const summaryHeaders=["Company","Most Recent Confirmed / Reported Layoff Wave","Number of Identified Layoff Events","Confirmed WARN-backed Positions Identified","FY2026 Net Workforce Change","Current Openings","Openings Published After Major Mar-2026 Layoff Wave","% Current Openings Published After Major Layoff Wave","Main Layoff-Affected Functions","Main Current Hiring Functions","Functional Overlap","Geographic Overlap","Overall Workforce Signal","Interpretation","Last Updated"];
summary.getRange("A1:O2").values=[summaryHeaders,["Oracle","2026-03-31 major reported wave; 2026-08-12 planned round not confirmed completed",new Set(events.map(e=>e["Event ID"])).size,null,"Approx. -21,000 / -13% net workforce change; not a layoff count",null,null,null,"OCI/cloud; engineering; Oracle Health/consulting; sales; customer success; security; NetSuite",top(jobs,"Job Family"),"Strong broad functional overlap across cloud/infrastructure, engineering, consulting, sales, customer success and security","Strongest in United States; additional reported/current overlap in India, Canada and the Philippines","Simultaneous workforce reduction and substantial recruitment / likely workforce reallocation","Oracle is undergoing significant workforce restructuring while continuing substantial recruitment. Credible reporting and regulatory evidence identify layoffs across OCI/cloud, engineering, Oracle Health/consulting, sales, customer success, security and NetSuite. Current recruitment remains active in several of those same broad functions and geographies, and a large majority of current requisitions were published after the March 2026 wave. This supports simultaneous workforce reduction and recruitment/workforce reallocation, but does not establish one-for-one replacement.",lastUpdated]];
summary.getRange("D2").formulas=[[`=SUMIFS('LAYOFF_EVENTS'!$H$2:$H$${eventLast},'LAYOFF_EVENTS'!$C$2:$C$${eventLast},"WARN Notice",'LAYOFF_EVENTS'!$I$2:$I$${eventLast},"Confirmed")`]];
summary.getRange("F2").formulas=[[`=COUNTIF('JOB_OPENINGS'!$A$2:$A$${jobLast},A2)`]];
summary.getRange("G2").formulas=[[`=COUNTIFS('JOB_OPENINGS'!$A$2:$A$${jobLast},A2,'JOB_OPENINGS'!$P$2:$P$${jobLast},">"&DATE(2026,3,31))`]];
summary.getRange("H2").formulas=[["=IF(F2=0,\"\",G2/F2)"]];

const defs=[
 {id:"ORCL-2023-06-HEALTH",date:"2023-06-15",bu:"Oracle Health / Cerner",fn:"Consulting",geo:"United States",country:"US",evidence:"Medium"},
 {id:"ORCL-2024-11-OCI",date:"2024-11-03",bu:"OCI",fn:"Cloud / Infrastructure",geo:"United States",country:"US",evidence:"Medium"},
 {id:"ORCL-2025-08-WAVE",date:"2025-08-13",bu:"OCI",fn:"Cloud / Infrastructure",geo:"United States",country:"US",evidence:"High / Medium"},
 {id:"ORCL-2025-09-WAVE",date:"2025-09-02",bu:"Oracle Health / Cerner",fn:"Consulting",geo:"United States",country:"US",evidence:"High / Medium"},
 {id:"ORCL-2025-09-WAVE",date:"2025-09-02",bu:"Oracle Health / Cerner",fn:"Consulting",geo:"India",country:"IN",evidence:"Medium"},
 {id:"ORCL-2025-09-WAVE",date:"2025-09-02",bu:"NetSuite",fn:"Customer Support / Success",geo:"Philippines",country:"PH",evidence:"Medium"},
 {id:"ORCL-2026-03-31-WAVE",date:"2026-03-31",bu:"OCI",fn:"Cloud / Infrastructure",geo:"United States",country:"US",evidence:"High / Medium"},
 {id:"ORCL-2026-03-31-WAVE",date:"2026-03-31",bu:"Oracle Health / Cerner",fn:"Consulting",geo:"United States",country:"US",evidence:"High / Medium"},
 {id:"ORCL-2026-03-31-WAVE",date:"2026-03-31",bu:"NetSuite",fn:"Sales",geo:"United States",country:"US",evidence:"Medium"},
 {id:"ORCL-2026-03-31-WAVE",date:"2026-03-31",bu:null,fn:"Software Engineering",geo:"United States",country:"US",evidence:"High / Medium"},
 {id:"ORCL-2026-03-31-WAVE",date:"2026-03-31",bu:null,fn:"Cybersecurity",geo:"United States",country:"US",evidence:"Medium"}
];
const overlapHeaders=["Layoff Event ID","Layoff Event Date","Affected Business Unit","Affected Function","Affected Geography","Layoff Evidence Level","Current Matching Openings","Matching Openings Published After Layoff Date","Share Published After Layoff Date","Current Hiring Locations","Functional Overlap","Geographic Overlap","Temporal Overlap","Overall Overlap Strength","Interpretation","Limitations"];
const matched=d=>jobs.filter(j=>(!d.bu||j["Business Unit / Product Area"]===d.bu)&&j["Job Family"]===d.fn&&j.Country===d.country);
const overlapRows=defs.map(d=>{const current=matched(d);return [d.id,asDate(d.date),d.bu||"Multiple / Not Disclosed",d.fn,d.geo,d.evidence,null,null,null,top(current,"Location",3),null,null,null,null,current.length?"Current requisitions match the reported layoff area at broad business-unit/function/geography level; this may indicate selective rehiring or workforce reallocation.":"No current requisition matched this reported layoff area under the workbook's conservative business-unit, function and geography rules.","Broad taxonomy match only. A requisition is not a completed hire or proof of direct replacement."];});
overlap.getRangeByIndexes(0,0,overlapRows.length+1,overlapHeaders.length).values=[overlapHeaders,...overlapRows];
for(let i=0;i<defs.length;i++){
 const r=i+2,d=defs[i]; const cond=[`'JOB_OPENINGS'!$D$2:$D$${jobLast}`,q(d.fn),`'JOB_OPENINGS'!$I$2:$I$${jobLast}`,q(d.country)];
 if(d.bu)cond.push(`'JOB_OPENINGS'!$F$2:$F$${jobLast}`,q(d.bu));
 overlap.getRange(`G${r}`).formulas=[[`=COUNTIFS(${cond.join(",")})`]];
 overlap.getRange(`H${r}`).formulas=[[`=COUNTIFS(${cond.concat([`'JOB_OPENINGS'!$P$2:$P$${jobLast}`,`">"&B${r}`]).join(",")})`]];
 overlap.getRange(`I${r}`).formulas=[[`=IF(G${r}=0,"",H${r}/G${r})`]];
 overlap.getRange(`K${r}`).formulas=[[`=IF(G${r}=0,"No current broad match","Yes — broad function match")`]];
 overlap.getRange(`L${r}`).formulas=[[`=IF(G${r}=0,"No current geographic match","Yes — current postings in reported geography")`]];
 overlap.getRange(`M${r}`).formulas=[[`=IF(H${r}=0,"No post-event postings","Yes — post-event requisitions present")`]];
 overlap.getRange(`N${r}`).formulas=[[`=IF(G${r}=0,"None",IF(I${r}>=0.75,"Strong",IF(I${r}>=0.4,"Moderate","Limited")))`]];
}

const pubStart=defs.length+4;
const cutoffs=[[2025,8,13],[2025,9,2],[2026,3,31],[2026,5,31],[2026,6,22]];
const pubFamilies=["TOTAL","Cloud / Infrastructure","Software Engineering","Consulting","Sales","Operations","AI / ML / Data Science","Customer Support / Success","Cybersecurity"];
overlap.getRange(`A${pubStart}:H${pubStart}`).values=[["Job Family","Current Openings","After 13 Aug 2025","After 2 Sep 2025","After 31 Mar 2026","After 31 May 2026","After 22 Jun 2026","% After 31 Mar 2026"]];
overlap.getRange(`A${pubStart+1}:A${pubStart+pubFamilies.length}`).values=pubFamilies.map(x=>[x]);
for(let i=0;i<pubFamilies.length;i++){
 const r=pubStart+1+i,fam=pubFamilies[i],isTotal=fam==="TOTAL";
 overlap.getRange(`B${r}`).formulas=[[isTotal?`=COUNTIF('JOB_OPENINGS'!$A$2:$A$${jobLast},"Oracle")`:`=COUNTIF('JOB_OPENINGS'!$D$2:$D$${jobLast},A${r})`]];
 for(let c=0;c<cutoffs.length;c++){
  const col=String.fromCharCode(67+c),date=cutoffs[c];
  const familyCriteria=isTotal?"":`,'JOB_OPENINGS'!$D$2:$D$${jobLast},A${r}`;
  overlap.getRange(`${col}${r}`).formulas=[[`=COUNTIFS('JOB_OPENINGS'!$P$2:$P$${jobLast},">"&DATE(${date.join(",")})${familyCriteria})`]];
 }
 overlap.getRange(`H${r}`).formulas=[[`=IF(B${r}=0,"",E${r}/B${r})`]];
}

const buStart=pubStart+pubFamilies.length+3;
const bus=["OCI","Oracle Health / Cerner","NetSuite"];
overlap.getRange(`A${buStart}:F${buStart}`).values=[["Business Unit / Product Area","Current Explicitly Tagged Openings","Published After 31 Mar 2026","Share After 31 Mar 2026","Current Hiring Locations","Major Job Families"]];
overlap.getRange(`A${buStart+1}:A${buStart+bus.length}`).values=bus.map(x=>[x]);
for(let i=0;i<bus.length;i++){
 const r=buStart+1+i,b=bus[i],rows=jobs.filter(j=>j["Business Unit / Product Area"]===b);
 overlap.getRange(`B${r}`).formulas=[[`=COUNTIF('JOB_OPENINGS'!$F$2:$F$${jobLast},A${r})`]];
 overlap.getRange(`C${r}`).formulas=[[`=COUNTIFS('JOB_OPENINGS'!$F$2:$F$${jobLast},A${r},'JOB_OPENINGS'!$P$2:$P$${jobLast},">"&DATE(2026,3,31))`]];
 overlap.getRange(`D${r}`).formulas=[[`=IF(B${r}=0,"",C${r}/B${r})`]];
 overlap.getRange(`E${r}:F${r}`).values=[[top(rows,"Location",4),top(rows,"Job Family",4)]];
}

const timelineHeaders=["Date","Event","Event Type","Employees / Positions Affected","Business Unit","Function","Geography","Evidence Source","Confidence","Hiring Comparison Relevance"];
const first=id=>events.find(e=>e["Event ID"]===id);
const timeDefs=[
 ["2023-06-15","Oracle Health / Cerner reported layoffs","Layoff Wave","Reported hundreds; exact count not verified","Oracle Health / Cerner","Health-unit roles","United States / not fully disclosed","ORCL-2023-06-HEALTH","Medium","Establishes earlier Oracle Health reductions before current health/consulting recruitment"],
 ["2024-11-03","OCI reported layoffs","Layoff Wave","Reported several hundred; exact count not verified","OCI","Cloud infrastructure","United States","ORCL-2024-11-OCI","Medium","Compares earlier OCI reductions with current explicitly tagged OCI roles"],
 ["2025-08-13","OCI-focused US WARN notices and broader reported wave","WARN Notice / Layoff Wave","450 positions across selected WA/CA WARN records; broader wave not quantified","OCI / Multiple","OCI; Media Services; Sovereign Cloud","US; India and Canada also reported","ORCL-2025-08-WAVE","High / Medium","First required job-publication cutoff and direct OCI comparison"],
 ["2025-09-02","Further US WARN notices and wider international layoffs","WARN Notice / Layoff Wave","355 selected WA/CA WARN positions; global count not known","Oracle Health; OCI; NetSuite","Care Delivery; Consulting; cloud; ACS","US; India; Philippines; Canada","ORCL-2025-09-WAVE","High / Medium","Second required cutoff; expands overlap beyond OCI"],
 ["2026-03-05","Thousands of cuts reportedly planned","Planned / Reported Layoff","Not reliably quantifiable","Multiple","Multiple divisions","Global / not fully disclosed","ORCL-2026-03-05-PLANNED","Medium","Context only; not treated as completed"],
 ["2026-03-31","Major broad layoff wave and location-specific WARN evidence","Layoff Wave / WARN Notice","1,732 identified WA/CA/MO positions; global total unknown","OCI; Oracle Health; NetSuite; Other","Engineering; security; sales; cloud; customer success; consulting","US and other countries reported","ORCL-2026-03-31-WAVE","High / Medium","PRIMARY COMPARISON POINT for the 17 Aug 2026 hiring snapshot"],
 ["2026-06-22","FY2026 workforce disclosure","Workforce Disclosure","Approx. 21,000 / 13% net workforce decline — not a layoff count","Company-wide","Not disclosed","Global","ORCL-2026-06-22-DISCLOSURE","High","Retrospective workforce evidence; separate from event counts"],
 ["2026-08-12","Another round reportedly being prepared","Planned / Reported Layoff","Not disclosed","Multiple","Not reliably disclosed","Global / not fully disclosed","ORCL-2026-08-12-PLANNED","Medium","Planned only; snapshot predates confirmation of completion"]
];
const timeRows=timeDefs.map(x=>[asDate(x[0]),x[1],x[2],x[3],x[4],x[5],x[6],first(x[7])["Source URL"],x[8],x[9]]);
timeline.getRangeByIndexes(0,0,timeRows.length+1,timelineHeaders.length).values=[timelineHeaders,...timeRows];

const logHeaders=["Company","Careers URL","Careers Platform / ATS","Total Jobs Displayed","Data Accessible","Collection Method","Collection Date","Pagination Method","API / Embedded JSON Found","Issues / Limitations","Notes"];
log.getRange("A1:K2").values=[logHeaders,["Oracle",metadata.careers_url,"Oracle Recruiting Cloud / Candidate Experience",metadata.total_jobs_displayed,"Yes","Preserved anonymous structured JSON snapshot; listing pagination plus per-requisition details",lastUpdated,"finder=findReqs with limit and offset inside finder; stop at TotalJobsCount","Network/API endpoint found","Snapshot may differ from current live board; some ATS fields are null; business-unit tags require explicit title wording; classification remains conservative","17 Aug 2026 snapshot preserved: "+metadata.records_collected+" source records, "+metadata.normalized_records+" unique requisitions, "+(metadata.detail_failures||[]).length+" detail failures."]];
const mapHeaders=["Mapping Type","Standard Category","Keywords","Priority Order","Method / Notes","AI/ML Flag Logic","Cloud Flag Logic","Engineering Flag Logic"];
const mapRows=[]; let priority=1;
for(const [family,words] of Object.entries(config.families))mapRows.push(["Job Family",family,words.join("; "),priority++,"Matched against title, ATS category/function and structured skills; first matching family wins.",family==="AI / ML / Data Science"?config.flags.ai_ml.join("; "):"",family==="AI / ML / Data Science"?config.flags.cloud.join("; "):"",family==="AI / ML / Data Science"?config.flags.engineering.join("; "):""]);
priority=1; for(const [unit,words] of Object.entries(config.business_units))mapRows.push(["Business Unit / Product Area",unit,words.join("; "),priority++,"Conservative title-only explicit tag; ambiguous roles remain Other / Unclear.","","",""]);
mapRows.push(["Business Unit / Product Area","Other / Unclear","No explicit product-area keyword",priority,"Do not force-classify ambiguous jobs.","","",""]);
mapping.getRangeByIndexes(0,0,mapRows.length+1,mapHeaders.length).values=[mapHeaders,...mapRows];

summary.tables.add("A1:O2",true,"CompanySummaryTable").style="TableStyleMedium2";
layoffs.tables.add(`A1:T${eventLast}`,true,"LayoffEventsTable").style="TableStyleMedium2";
openings.tables.add(`A1:V${jobLast}`,true,"JobOpeningsTable").style="TableStyleMedium2";
overlap.tables.add(`A1:P${defs.length+1}`,true,"OverlapEventsTable").style="TableStyleMedium2";
overlap.tables.add(`A${pubStart}:H${pubStart+pubFamilies.length}`,true,"PublicationDateAnalysisTable").style="TableStyleMedium4";
overlap.tables.add(`A${buStart}:F${buStart+bus.length}`,true,"BusinessUnitOverlapTable").style="TableStyleMedium9";
timeline.tables.add(`A1:J${timeRows.length+1}`,true,"LayoffTimelineTable").style="TableStyleMedium2";
log.tables.add("A1:K2",true,"DataCollectionLogTable").style="TableStyleMedium2";
mapping.tables.add(`A1:H${mapRows.length+1}`,true,"FunctionMappingTable").style="TableStyleMedium2";
for(const s of sheets){const u=s.getUsedRange();u.format.font={name:"Aptos",size:10,color:"#172033"};u.format.verticalAlignment="top";u.format.wrapText=true;const h=s.getRangeByIndexes(0,0,1,u.columnCount);h.format={fill:"#173B57",font:{name:"Aptos Display",size:10,bold:true,color:"#FFFFFF"},horizontalAlignment:"center",verticalAlignment:"center",wrapText:true,borders:{bottom:{style:"medium",color:"#0F2638"}}};h.format.rowHeight=38;u.format.borders={insideHorizontal:{style:"thin",color:"#DCE5EC"}};}
summary.getRange("D2:H2").format.fill="#E6F4F1"; summary.getRange("K2:O2").format.fill="#EAF0F6";
timeline.getRange("A7:J7").format={fill:"#FFF3CD",font:{bold:true,color:"#7A4E00"},wrapText:true};
openings.getRange(`S2:S${jobLast}`).conditionalFormats.add("containsText",{text:"60+",format:{fill:"#FCE8E6",font:{color:"#A61B1B",bold:true}}});
openings.getRange(`S2:S${jobLast}`).conditionalFormats.add("containsText",{text:"0–7",format:{fill:"#E6F4EA",font:{color:"#176B36",bold:true}}});
summary.getRange("H2").format.numberFormat="0.0%"; summary.getRange("O2").format.numberFormat="yyyy-mm-dd";
layoffs.getRange(`D2:G${eventLast}`).format.numberFormat="yyyy-mm-dd"; layoffs.getRange(`H2:H${eventLast}`).format.numberFormat="#,##0";
openings.getRange(`P2:P${jobLast}`).format.numberFormat="yyyy-mm-dd"; openings.getRange(`Q2:Q${jobLast}`).format.numberFormat="yyyy-mm-dd hh:mm:ss"; openings.getRange(`R2:R${jobLast}`).format.numberFormat="#,##0"; openings.getRange(`U2:U${jobLast}`).format.numberFormat="yyyy-mm-dd";
overlap.getRange(`B2:B${defs.length+1}`).format.numberFormat="yyyy-mm-dd"; overlap.getRange(`I2:I${defs.length+1}`).format.numberFormat="0.0%"; overlap.getRange(`H${pubStart+1}:H${pubStart+pubFamilies.length}`).format.numberFormat="0.0%"; overlap.getRange(`D${buStart+1}:D${buStart+bus.length}`).format.numberFormat="0.0%";
timeline.getRange(`A2:A${timeRows.length+1}`).format.numberFormat="yyyy-mm-dd"; log.getRange("G2").format.numberFormat="yyyy-mm-dd";
const widths={COMPANY_SUMMARY:[12,34,14,18,27,14,20,18,38,34,34,34,32,68,13],LAYOFF_EVENTS:[22,12,22,16,14,14,14,14,13,42,28,25,16,22,52,30,55,28,15,70],JOB_OPENINGS:[11,38,12,24,22,27,34,17,10,17,18,38,11,11,13,13,23,14,15,48,13,11],LAYOFF_HIRING_OVERLAP:[22,14,26,24,18,16,15,18,15,35,25,28,27,19,55,60],LAYOFF_TIMELINE:[14,42,24,36,30,34,30,55,14,55],DATA_COLLECTION_LOG:[12,44,34,15,13,42,13,38,25,58,62],FUNCTION_MAPPING:[26,30,78,12,55,72,72,72]};
for(const s of sheets)widths[s.name].forEach((w,i)=>s.getRangeByIndexes(0,i,s.getUsedRange().rowCount,1).format.columnWidth=w);
summary.getRange("A2:O2").format.rowHeight=110; layoffs.getRange(`A2:T${eventLast}`).format.rowHeight=82; timeline.getRange(`A2:J${timeRows.length+1}`).format.rowHeight=70; log.getRange("A2:K2").format.rowHeight=90; mapping.getRange(`A2:H${mapRows.length+1}`).format.rowHeight=54;

await fs.mkdir(path.dirname(outPath),{recursive:true}); const output=await SpreadsheetFile.exportXlsx(wb); await output.save(outPath);
for(const [name,range] of [["COMPANY_SUMMARY","A1:O2"],["LAYOFF_EVENTS","A1:T12"],["JOB_OPENINGS","A1:V12"],["LAYOFF_HIRING_OVERLAP",`A1:P${buStart+bus.length}`],["LAYOFF_TIMELINE","A1:J9"],["DATA_COLLECTION_LOG","A1:K2"],["FUNCTION_MAPPING","A1:H18"]]){const preview=await wb.render({sheetName:name,range,autoCrop:"all",scale:1,format:"png"});await fs.mkdir(path.join(root,"work","previews"),{recursive:true});await fs.writeFile(path.join(root,"work","previews",name+".png"),new Uint8Array(await preview.arrayBuffer()));}
console.log((await wb.inspect({kind:"table",range:"COMPANY_SUMMARY!A1:O2",include:"values,formulas",tableMaxRows:3,tableMaxCols:15})).ndjson);
console.log((await wb.inspect({kind:"table",range:`LAYOFF_HIRING_OVERLAP!A${pubStart}:H${pubStart+pubFamilies.length}`,include:"values,formulas",tableMaxRows:12,tableMaxCols:8})).ndjson);
console.log((await wb.inspect({kind:"table",range:`LAYOFF_HIRING_OVERLAP!A${buStart}:F${buStart+bus.length}`,include:"values,formulas",tableMaxRows:6,tableMaxCols:6})).ndjson);
console.log((await wb.inspect({kind:"match",searchTerm:"#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",options:{useRegex:true,maxResults:200},summary:"final formula error scan"})).ndjson);
console.log(outPath);
