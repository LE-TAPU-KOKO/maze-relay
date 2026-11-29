import * as T from "./assets/vendor/three.module.js";

const scene=new T.Scene();
scene.background=new T.Color("#080c0a");
scene.fog=new T.FogExp2("#080c0a",.018);
const camera=new T.PerspectiveCamera(42,16/9,.1,200);
const render=new T.WebGLRenderer({antialias:true, preserveDrawingBuffer:true});
render.setSize(1280,720);
render.toneMapping=T.ACESFilmicToneMapping;
render.toneMappingExposure=1.22;
document.body.append(render.domElement);
scene.add(new T.HemisphereLight(0xadc2b6,0x19261c,2.15));
for(const [color,power,x,y,z] of [[0xdce5b3,3.3,-8,18,10],[0x468de2,1.4,9,6,-11]]){
 const light=new T.DirectionalLight(color,power);
 light.position.set(x,y,z);
 scene.add(light);
}
const map=await (await fetch("./assets/maze.json")).json();
const side=Math.sqrt(map.grid.length);
const at=i=>new T.Vector3(i%side-side/2+.5,0,Math.floor(i/side)-side/2+.5);
function slab(w,h,d,x,y,z,material){
 const m=new T.Mesh(new T.BoxGeometry(w,h,d),material);
 m.position.set(x,y,z);scene.add(m);return m;
}
const ground=new T.MeshStandardMaterial({color:0x132016,roughness:.72,metalness:.37});
slab(35,.35,35,0,-.25,0,ground);
const cells=Array.from(map.grid).map((c,i)=>c==="#"?i:-1).filter(i=>i>=0);
const geometry=new T.BoxGeometry(.965,1,.965);
const wall=new T.InstancedMesh(geometry,new T.MeshStandardMaterial({color:0x586653,metalness:.62,roughness:.32}),cells.length);
const object=new T.Object3D();
for(const [n,i] of cells.entries()){
 const p=at(i), height=.23+(Math.sin((i+12)*87.612)*.5+.5)*1.3;
 object.position.set(p.x,height/2,p.z);
 object.scale.set(1,height,1);object.updateMatrix();wall.setMatrixAt(n,object.matrix);
}
scene.add(wall);
const grid=new T.GridHelper(34,34,0x4f6352,0x334137);grid.position.y=-.07;scene.add(grid);
const nodes=map.path.map(at);
const segments=[];
const lime=new T.MeshBasicMaterial({color:0xc7ff75});
const beam=new T.MeshBasicMaterial({color:0x4b7428,transparent:true,opacity:.44});
for(let i=1;i<nodes.length;i++){
 const a=nodes[i-1],b=nodes[i],mid=a.clone().lerp(b,.5);
 const step=slab(Math.abs(a.x-b.x)+.15,.06,Math.abs(a.z-b.z)+.15,mid.x,.08,mid.z,lime);
 const halo=slab(Math.abs(a.x-b.x)+.48,.04,Math.abs(a.z-b.z)+.48,mid.x,.05,mid.z,beam);
 segments.push([step,halo]);
}
const p=slab(.31,.31,.31,nodes[0].x,.24,nodes[0].z,lime);
const emitter=new T.PointLight(0x9eff51,19,7,1.8);scene.add(emitter);
const rand=i=>Math.sin(i*193.417)*.5+.5;
const v=[];
for(let i=0;i<620;i++)v.push((rand(i+12)-.5)*70,1+rand(i+90)*10,(rand(i+203)-.5)*56);
const dust=new T.BufferGeometry();dust.setAttribute("position",new T.Float32BufferAttribute(v,3));
scene.add(new T.Points(dust,new T.PointsMaterial({color:0xa8cba7,size:.039,transparent:true,opacity:.37})));
const smooth=x=>x*x*(3-2*x);
window.drawFrame=(t)=>{
 const u=t<8?smooth(Math.min(1,t/7.5)):smooth(Math.min(1,(t-8)/5));
 const route=t<8?Math.max(0,Math.min(1,(t-.35)/6.4)):1;
 const pos=(nodes.length-1)*route, index=Math.floor(pos);
 segments.forEach((pair,j)=>pair.forEach(mesh=>{mesh.visible=j<index}));
 const cursor=nodes[index].clone().lerp(nodes[Math.min(nodes.length-1,index+1)],pos-index);
 p.position.set(cursor.x,.26,cursor.z);
 emitter.position.set(cursor.x,1.25,cursor.z);
 if(t<8){
   camera.position.set(30-21*u,25+14*u,32-11*u);
   camera.lookAt(-3+4*u,0,-1);
 }else{
   camera.position.set(9+20*u,39-20*u,21+16*u);
   camera.lookAt(1-4*u,0,-1);
 }
 render.render(scene,camera);
};
drawFrame(0);
