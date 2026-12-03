const E=require(__dirname + '/engine.js');const D=__dirname + '/../dataset/data/';
const raw={};for(const f of ['resolved_cases','open_cases','bugs','playbooks','test_tickets','product_reference'])raw[f]=require(D+f+'.json');
const idx=E.buildIndex(raw);const only=process.argv[2];
let ok=0,n=0;
for(const r of E.evaluate(idx,idx.data.scenarios)){ if(only&&r.scenario.id!==only)continue;
 const s=r.res.signals;
 console.log('\n==',r.scenario.id,r.pass?'PASS':'FAIL','novel',r.res.novel,'live',r.res.live.map(m=>m.id).join(','),'| v',s.version,'c',s.components.join('/'),'e',s.errors.join('/'),'ch:',s.recent_change,'| sym',s.symptoms.join('/'));
 for(const c of r.checks){n++;if(c.pass)ok++;else console.log('  X',c.label,c.rank);}
 for(const k of ['bug','playbook','resolved','open']) console.log('  ',k.padEnd(8), r.res.groups[k].map(m=>m.id+':'+m.confidence.toFixed(2)+(m.flags.filter(f=>f.kind!=='live').length?'['+m.flags.filter(f=>f.kind!=='live').map(f=>f.kind).join(',')+']':'')).join('  '));
 if(only) r.res.briefing.forEach(b=>console.log('   >',b.text));
}
console.log('\nchecks',ok,'/',n);
