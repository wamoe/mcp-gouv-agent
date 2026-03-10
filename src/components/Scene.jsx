import { Suspense, useEffect } from 'react'
import { FogExp2, Color } from 'three'
import { useThree } from '@react-three/fiber'
import FPSController from './FPSController.jsx'
import ProceduralLevel from './ProceduralLevel.jsx'
import Effects from './Effects.jsx'

/**
 * Scene — wires together all sub-systems:
 *  • Deep-black background + exponential fog (BLAME! atmosphere)
 *  • Procedurally-generated level geometry
 *  • FPS camera controller with head-bob
 *  • Post-processing pass stack
 */
export default function Scene() {
  const { scene, gl } = useThree()

  useEffect(() => {
    // Pure black skybox — the void between structures.
    scene.background = new Color(0x000000)

    // Exponential fog: near-zero at origin, quickly obscures distant geometry.
    // This is essential to both the aesthetic AND performance (culls far rooms).
    scene.fog = new FogExp2(0x050505, 0.022)

    // Tone-mapping tweaked for high-contrast monochrome look.
    gl.setClearColor(0x000000, 1)
  }, [scene, gl])

  return (
    <>
      {/* Minimal ambient light — structures emerge from near-darkness */}
      <ambientLight intensity={0.05} color={0xffffff} />

      {/* Primary "industrial" directional light — harsh top-down */}
      <directionalLight
        position={[10, 40, 10]}
        intensity={0.6}
        color={0xddeeff}
        castShadow
        shadow-mapSize={[1024, 1024]}
        shadow-camera-far={200}
      />

      {/* Secondary fill from below — simulates bounced light from glowing floor panels */}
      <pointLight position={[0, -5, 0]} intensity={0.3} color={0x334466} distance={60} />

      <Suspense fallback={null}>
        {/* First-person camera + movement system */}
        <FPSController />

        {/* Procedurally-generated megastructure rooms */}
        <ProceduralLevel seed={42} roomCount={12} />
      </Suspense>

      {/* Full-screen post-processing stack */}
      <Effects />
    </>
  )
}
