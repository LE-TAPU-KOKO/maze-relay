import React, { Suspense, useEffect, useLayoutEffect, useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { ContactShadows, Environment } from "@react-three/drei";
import { Bloom, EffectComposer } from "@react-three/postprocessing";
import { CatmullRomCurve3, Color, LoadingManager, MathUtils, Object3D, TubeGeometry, Vector3 } from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

const SIZE = 30;
const point = (index, y=0) => new Vector3(index % SIZE - 14.5, y, Math.floor(index / SIZE) - 14.5);
const lime = new Color("#B8FF3C").multiplyScalar(3.1);
const coral = "#FF6B4A";
const view = new Vector3(35,42,36);
const clamp = MathUtils.clamp;
const smooth = value => MathUtils.smoothstep(clamp(value,0,1),0,1);
const studioAssets = new LoadingManager().setURLModifier(url=>url.endsWith("/studio_small_03_1k.hdr") ? "/scene/studio_small_03_1k.hdr" : url);
const localStudio = loader => {loader.manager=studioAssets;};

function RefreshLighting() {
  const invalidate=useThree(state=>state.invalidate);
  useLayoutEffect(()=>invalidate(),[invalidate]);
  return null;
}

function tube(path,radius,y) {
  if (path.length<2) return null;
  // Additional points at corners keep rounded curves inside the traversable tile.
  const samples=path.flatMap((cell,index)=>{
    const vector=point(cell,y);
    if(index===0 || index===path.length-1) return [vector];
    return [vector.clone().lerp(point(path[index-1],y),.15),vector,vector.clone().lerp(point(path[index+1],y),.15)];
  });
  const curve=new CatmullRomCurve3(samples,false,"centripetal");
  return {curve, geometry:new TubeGeometry(curve,(path.length-1)*8,radius,6,false)};
}

function Trace({model,color,glow=false,mesh}) {
  if (!model) return null;
  return <mesh ref={mesh} geometry={model.geometry}>
    <meshBasicMaterial color={color} toneMapped={false} transparent={!glow} opacity={glow ? 1 : .52}/>
  </mesh>;
}

function Terrain({grid,path,branch,progress,tilt,requestFrame,onReady,onLost}) {
  const walls=useRef(null), stand=useRef(null), verified=useRef(null), failure=useRef(null), light=useRef(null);
  const {gl, camera, size, invalidate}=useThree();
  const indexes=useMemo(()=>[...grid].flatMap((cell,index)=>cell==="#" ? [index] : []),[grid]);
  const geometry=useMemo(()=>new RoundedBoxGeometry(.94,.88,.94,1,.075),[]);
  const spare=useMemo(()=>new Object3D(),[]);
  const traces=useMemo(()=>({pass:tube(path,.081,.16), fail:tube(branch,.047,.151)}),[path,branch]);
  const lens=useRef({x:0,y:0});
  const firstFrame=useRef(null);
  const tip=useMemo(()=>new Vector3(),[]);

  useLayoutEffect(()=>{
    for(const [ordinal,index] of indexes.entries()){
      spare.position.copy(point(index,.35 + ((index * 13) % 9)/95));
      spare.updateMatrix();
      walls.current.setMatrixAt(ordinal,spare.matrix);
    }
    walls.current.instanceMatrix.needsUpdate=true;
    walls.current.computeBoundingSphere();
  },[indexes,spare]);
  useEffect(()=>{
    const canvas=gl.domElement;
    canvas.addEventListener("webglcontextlost",onLost);
    requestFrame.current=invalidate;
    return ()=>{
      cancelAnimationFrame(firstFrame.current);
      firstFrame.current=null;
      requestFrame.current=null;
      canvas.removeEventListener("webglcontextlost",onLost);
    };
  },[gl,invalidate,onLost,requestFrame]);
  useEffect(()=>()=>geometry.dispose(),[geometry]);
  useEffect(()=>()=>{traces.pass?.geometry.dispose();traces.fail?.geometry.dispose();},[traces]);

  useFrame((_,delta)=>{
    if(firstFrame.current===null) firstFrame.current=requestAnimationFrame(onReady);
    const amount=progress.current;
    const failureTime=smooth(amount/.30);
    const verifiedTime=smooth((amount-.30)/.50);
    const retreat=smooth((amount-.80)/.20);
    const blend=1-Math.exp(-Math.min(delta,.06)*9);
    lens.current.x=MathUtils.lerp(lens.current.x,tilt.current.x*.06,blend);
    lens.current.y=MathUtils.lerp(lens.current.y,tilt.current.y*.06,blend);
    stand.current.rotation.set(lens.current.y,lens.current.x,0);
    camera.position.copy(view);
    camera.lookAt(0,-.78,0);
    const fit=Math.min(size.height/42,size.width/45.5);
    camera.zoom=fit*(1+.075*failureTime-.035*retreat);
    camera.updateProjectionMatrix();
    // A short preview is present on arrival. Scroll reveals the rest without moving the geometry.
    const shownPass=.174+.826*verifiedTime;
    const shownFail=.37+.63*failureTime;
    if (failure.current) {
      const mesh=failure.current;
      mesh.geometry.setDrawRange(0,36*Math.floor(mesh.geometry.parameters.tubularSegments*shownFail));
    }
    if (verified.current) {
      const mesh=verified.current;
      mesh.geometry.setDrawRange(0,36*Math.floor(mesh.geometry.parameters.tubularSegments*shownPass));
      const moving=traces.pass.curve.getPointAt(shownPass,tip);
      light.current.position.set(moving.x,.90,moving.z);
      light.current.intensity=5.5*(1-.45*retreat);
    }
    if (Math.abs(lens.current.x-tilt.current.x*.06)+Math.abs(lens.current.y-tilt.current.y*.06)>.00015) invalidate();
  });

  const start=point(path[0],.17), goal=point(path.at(-1),.17);
  return <>
    <ambientLight intensity={1.35}/>
    <directionalLight position={[-14,26,9]} intensity={3.9} color="#E9F1FE"/>
    <directionalLight position={[14,8,-13]} intensity={.62} color="#C7D6EA"/>
    <Suspense fallback={null}>
      <Environment preset="studio" extensions={localStudio} environmentIntensity={.43}/>
      <RefreshLighting/>
    </Suspense>
    <group ref={stand}>
      <mesh position={[0,-.67,0]}>
        <boxGeometry args={[31.6,1.04,31.6]}/>
        <meshStandardMaterial color="#111820" roughness={.82}/>
      </mesh>
      <mesh position={[0,-.15,0]}>
        <boxGeometry args={[30.35,.53,30.35]}/>
        <meshStandardMaterial color="#202A35" roughness={.9}/>
      </mesh>
      <gridHelper args={[30,30,"#25333e","#25333e"]} position={[0,.117,0]}/>
      <instancedMesh ref={walls} args={[geometry,undefined,indexes.length]}>
        <meshStandardMaterial color="#1C242E" roughness={.76} metalness={.08}/>
      </instancedMesh>
      <Trace model={traces.fail} color={coral} mesh={failure}/>
      <Trace model={traces.pass} color={lime} glow mesh={verified}/>
      <mesh position={start}><sphereGeometry args={[.21,12,8]}/><meshBasicMaterial color="#8CEBFF" toneMapped={false}/></mesh>
      <mesh position={goal}><sphereGeometry args={[.18,12,8]}/><meshBasicMaterial color="#E5F5C6"/></mesh>
      <pointLight ref={light} color="#B8FF3C" distance={4.5} decay={2}/>
    </group>
    <ContactShadows position={[0,-1.6,0]} opacity={.43} scale={51} blur={2.5} far={10} resolution={512} frames={1} color="#273544"/>
    <EffectComposer multisampling={0} depthBuffer={false}>
      <Bloom mipmapBlur luminanceThreshold={1.1} luminanceSmoothing={.19} intensity={.71} levels={5} radius={.63}/>
    </EffectComposer>
  </>;
}

export default function MazeScene(props) {
  if (props.grid.length!==SIZE*SIZE || props.path.length<2) return null;
  return <Canvas orthographic frameloop="demand" dpr={[1,1.65]}
    camera={{position:[35,36,36],near:.1,far:200}}
    gl={{alpha:true,antialias:true,powerPreference:"high-performance"}}
    fallback={null}>
    <Terrain {...props}/>
  </Canvas>;
}
