import { Canvas } from '@react-three/fiber'
import { Stats } from '@react-three/drei'
import Scene from './components/Scene.jsx'
import HUD from './components/HUD.jsx'

/**
 * App — root component.
 * Sets up the R3F Canvas with the correct renderer settings for the
 * dark, high-contrast BLAME! aesthetic (linear colour space, no default
 * clear colour so our custom Skybox takes full control).
 */
export default function App() {
  return (
    <>
      {/* Full-viewport Three.js canvas */}
      <Canvas
        style={{ position: 'fixed', inset: 0 }}
        gl={{
          antialias: false,        // deliberately pixelated / rough
          powerPreference: 'high-performance',
        }}
        camera={{ fov: 75, near: 0.1, far: 800 }}
        shadows
      >
        <Scene />
        {/* Development stats overlay – remove for production */}
        <Stats showPanel={0} className="stats" />
      </Canvas>

      {/* 2-D HUD overlay rendered outside the canvas */}
      <HUD />
    </>
  )
}
