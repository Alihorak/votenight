// Builds the world map for the "Map" country-name screen: country shapes (Natural Earth via world-atlas, simplified)
// projected to a flat Mercator map, plus one point per country code (largest land area, or a fixed spot for regions).
// Writes web/map.json – tools/build.py puts it into the app.
import fs from 'fs';import path from 'path';import {fileURLToPath} from 'url';import {createRequire} from 'module';
import {feature} from 'topojson-client';import {presimplify,simplify,quantile} from 'topojson-simplify';import * as d3 from 'd3-geo';import iso from 'i18n-iso-countries';
const require=createRequire(import.meta.url);const R=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const src=fs.readFileSync(path.join(R,'web','src.html'),'utf8');
const C=JSON.parse(src.slice(src.indexOf('const C=')+8,src.indexOf(';',src.indexOf('const C='))));
const FIX={XAB:[41.0,43.0],XAZ:[-25.7,37.8],XBL:[2.65,39.57],XBQ:[-2.68,43.0],BQ:[-68.27,12.15],XBC:[-123.1,49.3],IC:[-15.4,28.1],XCA:[2.17,41.39],XCE:[-5.32,35.89],CX:[105.67,-10.45],CC:[96.87,-12.17],XCO:[8.74,41.92],XCR:[34.1,44.95],XEN:[-1.5,52.6],EU:[4.35,50.85],XGA:[-90.3,-0.7],GI:[-5.35,36.14],XHI:[-157.86,21.31],XK:[20.9,42.6],XMD:[-16.9,32.65],MQ:[-61.0,14.65],XML:[-2.94,35.29],XNT:[4.35,50.88],XNC:[33.6,35.25],XNI:[-6.6,54.65],XOK:[-2.96,58.98],XOS:[43.97,42.23],XRN:[-109.35,-27.12],XSB:[-63.23,17.63],XSR:[9.0,40.0],XSC:[-4.1,56.6],XSI:[14.1,37.5],XSE:[-62.98,17.49],XSO:[45.0,9.6],XTB:[88.5,31.5],TK:[-171.8,-9.2],XTR:[29.4,47.2],TV:[179.2,-8.52],XUN:[-73.97,40.75],XWA:[-3.7,52.3]};
const w=presimplify(require('world-atlas/countries-50m.json'));const s=simplify(w,quantile(w,0.5));
const fc=feature(s,s.objects.countries);
// simplification can flip a ring the wrong way round, which d3 then draws as "the whole world except this shape" – turn those back
const fixP=p=>d3.geoArea({type:'Polygon',coordinates:p})>2*Math.PI?p.map(r=>r.slice().reverse()):p;
let flipped=0;fc.features.forEach(f=>{const g=f.geometry;if(!g)return;if(g.type==='Polygon'){const n=fixP(g.coordinates);if(n!==g.coordinates){flipped++;g.coordinates=n}}else if(g.type==='MultiPolygon')g.coordinates=g.coordinates.map(p=>{const n=fixP(p);if(n!==p)flipped++;return n})});if(flipped)console.log('map: fixed',flipped,'rings');const fcFull=feature(w,w.objects.countries);
const W=4000;const pr=d3.geoMercator().fitWidth(W,{type:'Sphere'});const H=Math.round(pr([0,-84])[1]);const gp=d3.geoPath(pr).digits(1);
const a2=f=>iso.numericToAlpha2(String(f.id).padStart(3,'0'));
const big=f=>{const g=f.geometry;if(!g)return null;if(g.type==='Polygon')return g;let b=null,ba=-1;for(const c of g.coordinates){const p={type:'Polygon',coordinates:c};const a=d3.geoArea(p);if(a>ba){ba=a;b=p}}return b};
const shapes={},pts={},box={};const want=new Set(C.map(c=>c[0]));
fc.features.forEach((f,i)=>{const k=a2(f);const d=gp(f);if(!d)return;const key=k&&want.has(k)?k:'_'+i;shapes[key]=(shapes[key]||'')+d;const b=gp.bounds(f),o=box[key];box[key]=o?[Math.min(o[0],b[0][0]),Math.min(o[1],b[0][1]),Math.max(o[2],b[1][0]),Math.max(o[3],b[1][1])].map(v=>+v.toFixed(1)):[b[0][0],b[0][1],b[1][0],b[1][1]].map(v=>+v.toFixed(1))});
fcFull.features.forEach(f=>{const k=a2(f);if(k&&want.has(k)&&!pts[k]){const b=big(f);if(b){const p=pr(d3.geoCentroid(b));pts[k]=[+p[0].toFixed(1),+p[1].toFixed(1)]}}});
for(const k in FIX){const p=pr(FIX[k]);pts[k]=[+p[0].toFixed(1),+p[1].toFixed(1)]}
const miss=[...want].filter(k=>!pts[k]);if(miss.length)console.log('map: no point for',miss.join(','));
// all land in one path from the same simplified data as the countries, so it lines up with the borders; drawn as one fill (much faster than every country)
const lf=feature(s,s.objects.land);(lf.features||[lf]).forEach(f=>{const g=f.geometry;if(!g)return;if(g.type==='Polygon')g.coordinates=fixP(g.coordinates);else if(g.type==='MultiPolygon')g.coordinates=g.coordinates.map(fixP)});const land=gp(lf)||'';
fs.writeFileSync(path.join(R,'web','map.json'),JSON.stringify({w:W,h:H,s:shapes,b:box,p:pts,l:land}));
console.log('map: %d shapes, %d points, %d KB',Object.keys(shapes).length,Object.keys(pts).length,Math.round(fs.statSync(path.join(R,'web','map.json')).size/1024));
