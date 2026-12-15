import { useEffect, useMemo, useRef } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { BufferGeometry, Float32BufferAttribute } from 'three';

function Particles() {
  const points=useRef();
  const geometry=useMemo(()=>{
    const positions=[];
    for(let i=0;i<360;i++){
      const t=i/360;
      const angle=i*2.399963;
      const radius=.25+Math.sqrt(t)*1.5;
      positions.push(Math.cos(angle)*radius,Math.sin(angle)*radius*.72,(Math.random()-.5)*.65);
    }
    const g=new BufferGeometry();
    g.setAttribute('position',new Float32BufferAttribute(positions,3));
    return g;
  },[]);
  useEffect(()=>()=>geometry.dispose(),[geometry]);
  const reduced=useMemo(()=>window.matchMedia('(prefers-reduced-motion: reduce)').matches,[]);
  useFrame((state,delta)=>{
    if(!points.current||reduced)return;
    points.current.rotation.y+=delta*.035;
    points.current.rotation.x+=(state.pointer.y*.07-points.current.rotation.x)*.025;
    points.current.rotation.z+=(state.pointer.x*.05-points.current.rotation.z)*.025;
  });
  return <points ref={points} geometry={geometry}><pointsMaterial color="#FF3D8B" size={.018} sizeAttenuation transparent opacity={.72} depthWrite={false}/></points>;
}

export default function ParticleCanvas(){return <Canvas className="particle-canvas" camera={{position:[0,0,5],fov:48}} dpr={[1,1.25]} gl={{alpha:true,antialias:false}} aria-hidden="true"><Particles/></Canvas>}
