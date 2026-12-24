import {createRequire} from 'module';import fs from 'fs';import {buildSync} from 'esbuild';
const {chromium}=createRequire('/')(process.env.PW);buildSync({entryPoints:['main.js'],bundle:true,outfile:'out.js',format:'iife'});fs.mkdirSync('png',{recursive:true});
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});const p=await b.newPage({viewport:{width:1000,height:760}});p.on('pageerror',e=>console.log('ERR',e.message));p.on('console',m=>m.type()==='error'&&console.log(m.text().slice(0,600)));
await p.setContent('<body>');await p.addScriptTag({path:'out.js'});await p.waitForFunction('window.ready');const all=await p.evaluate('keys');
if(process.argv[2]==='sheet'){const o=await p.evaluate('sheet()');fs.writeFileSync(process.argv[3],Buffer.from(o.d.split(',')[1],'base64'));console.log(o.rows,o.order.join(' '));await b.close();process.exit()}
for(const k of process.argv[2]?process.argv[2].split(','):all){try{const d=await p.evaluate(k=>shot(k),k);fs.writeFileSync(`png/${k}.png`,Buffer.from(d.split(',')[1],'base64'))}catch(e){console.log(k,e.message.slice(0,300))}}await b.close();
