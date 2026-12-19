import { readFile, writeFile, readdir } from "node:fs/promises";
import path from "node:path";
const ROOT=path.resolve(import.meta.dirname,"../..");
const main=path.join(ROOT,"evidence/gif"), bugs=path.join(ROOT,"test/evidence/bughunt");
function inspect(b){
  if(!["GIF87a","GIF89a"].includes(b.toString("ascii",0,6)))throw Error("bad GIF signature");
  const width=b.readUInt16LE(6),height=b.readUInt16LE(8),packed=b[10];let p=13;
  if(packed&0x80)p+=3*(2**((packed&7)+1));
  const delays=[];let frames=0;
  function blocks(){while(true){const n=b[p++];if(n===0)return;p+=n;}}
  while(p<b.length){const tag=b[p++];if(tag===0x3b)break;if(tag===0x21){const label=b[p++];if(label===0xf9){const n=b[p++];delays.push(b.readUInt16LE(p+1)*10);p+=n+1;}else blocks();}else if(tag===0x2c){frames++;const descriptor=b.subarray(p,p+9);p+=9;const local=descriptor[8];if(local&0x80)p+=3*(2**((local&7)+1));p++;blocks();}else throw Error(`unknown GIF block 0x${tag.toString(16)}`);}
  const duration_ms=delays.reduce((a,x)=>a+x,0);return{width,height,frames,duration_ms,fps:duration_ms?frames/(duration_ms/1000):0,bytes:b.length};
}
const paths=[...(await readdir(main)).filter(x=>/^TC-.*\.gif$/.test(x)).map(x=>[main,x]),...(await readdir(bugs)).filter(x=>/^TC-.*\.gif$/.test(x)).map(x=>[bugs,x])];
const results=[];
for(const [dir,name]of paths){const info=inspect(await readFile(path.join(dir,name)));const pass=info.width===960&&Math.abs(info.fps-10)<0.01&&info.duration_ms<=20000&&info.bytes<=3*1024*1024;results.push({path:path.relative(ROOT,path.join(dir,name)),...info,status:pass?"PASS":"FAIL"});}
const expectedMain=49,mainCount=results.filter(x=>x.path.startsWith("evidence/gif/")).length;
const summary={checked:results.length,main_gifs:mainCount,bughunt_gifs:results.length-mainCount,expected_main:expectedMain,pass:results.every(x=>x.status==="PASS")&&mainCount===expectedMain,limits:{fps:10,width_px:960,max_duration_seconds:20,max_bytes:3145728}};
const doc={summary,results};await writeFile(path.join(ROOT,"test/evidence/gif-validation.json"),JSON.stringify(doc,null,2)+"\n");
let report=await readFile(path.join(ROOT,"test/TEST-REPORT.md"),"utf8");
report=report.replace(/\n\*\*GIF validation:\*\*[^\n]*\n/g,"\n");
const evidenceLine=`\n**GIF validation:** ${summary.pass?"PASS":"FAIL"} · ${summary.checked}/${summary.checked} checked (${summary.main_gifs}/49 D4 · ${summary.bughunt_gifs} D5), width 960 px, 10 fps, duration ≤20 s, size ≤3 MB. [Validation details](evidence/gif-validation.json).\n`;
report=report.replace("\n**Failure classification:**",`${evidenceLine}\n**Failure classification:**`);
await writeFile(path.join(ROOT,"test/TEST-REPORT.md"),report);
console.log(JSON.stringify(summary));
if(!summary.pass||results.some(x=>x.status!=="PASS"))process.exitCode=1;
