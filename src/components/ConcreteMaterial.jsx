import { shaderMaterial } from '@react-three/drei'
import { extend, useFrame } from '@react-three/fiber'
import { useRef } from 'react'

// ─── Raw GLSL sources (inlined so Vite's ?raw import isn't needed) ────────────

const vertexShader = /* glsl */`
varying vec2 vUv;
varying vec3 vWorldPos;
varying vec3 vNormal;

void main() {
  vUv       = uv;
  vWorldPos = (modelMatrix * vec4(position, 1.0)).xyz;
  vNormal   = normalize(normalMatrix * normal);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`

const fragmentShader = /* glsl */`
uniform float uTime;
uniform float uTileScale;
uniform float uDarkness;

varying vec2 vUv;
varying vec3 vWorldPos;
varying vec3 vNormal;

// ── hash + value noise ──────────────────────────────────────────────────────
float hash(vec2 p) {
  p = fract(p * vec2(127.1, 311.7));
  p += dot(p, p + 19.19);
  return fract(p.x * p.y);
}

float valueNoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float a = hash(i);
  float b = hash(i + vec2(1.0, 0.0));
  float c = hash(i + vec2(0.0, 1.0));
  float d = hash(i + vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

// 5-octave fBm
float fbm(vec2 p) {
  float value = 0.0;
  float amp   = 0.5;
  float freq  = 1.0;
  for (int i = 0; i < 5; i++) {
    value += amp * valueNoise(p * freq);
    amp   *= 0.5;
    freq  *= 2.0;
  }
  return value;
}

// Horizontal cast-concrete mould lines
float striations(vec2 uv, float scale) {
  float y    = uv.y * scale;
  float wave = 0.04 * valueNoise(vec2(uv.x * 3.0, uv.y * 0.8));
  float line = abs(fract(y + wave) - 0.5);
  return smoothstep(0.48, 0.50, line);
}

void main() {
  // World-space UV so geometry seams are invisible
  vec2 uvFloor = vWorldPos.xz * uTileScale;
  vec2 uvWallX = vWorldPos.zy * uTileScale;
  vec2 uvWallZ = vWorldPos.xy * uTileScale;

  // Triplanar blend driven by surface normal
  vec3 blend = abs(vNormal);
  blend = pow(blend, vec3(4.0));
  blend /= (blend.x + blend.y + blend.z + 0.001);

  float noiseX = fbm(uvWallX * 1.7);
  float noiseY = fbm(uvFloor * 1.7);
  float noiseZ = fbm(uvWallZ * 1.7);
  float base = 0.28 + 0.12 * (noiseX * blend.x + noiseY * blend.y + noiseZ * blend.z);

  float striaX = striations(uvWallX, 18.0);
  float striaY = striations(uvFloor, 18.0);
  float striaZ = striations(uvWallZ, 18.0);
  float stria  = (striaX * blend.x + striaY * blend.y + striaZ * blend.z) * 0.18;

  float microX = fbm(uvWallX * 6.0);
  float microY = fbm(uvFloor * 6.0);
  float microZ = fbm(uvWallZ * 6.0);
  float micro  = (microX * blend.x + microY * blend.y + microZ * blend.z) * 0.08;

  // Subtle animated shimmer — slow electrical hum across the megastructure.
  // Uses uTime to shift noise phase at ~0.5 units/second so it is barely
  // perceptible yet reinforces the "living infrastructure" atmosphere.
  float flicker = 0.012 * valueNoise(vec2(uv.x * 0.5 + uTime * 0.08, uv.y * 0.5));

  float c = clamp((base - stria + micro + flicker) * (1.0 - uDarkness), 0.0, 1.0);
  gl_FragColor = vec4(c, c, c, 1.0);
}
`

// ─── Create and register the custom shader material ──────────────────────────

const ConcreteMaterialImpl = shaderMaterial(
  // Uniforms (default values)
  {
    uTime:      0,
    uTileScale: 0.04,  // world-units per tile repetition
    uDarkness:  0.0,
  },
  vertexShader,
  fragmentShader
)

// Register with R3F so we can use <concreteMaterial /> in JSX
extend({ ConcreteMaterialImpl })

/**
 * ConcreteMaterial — drop-in replacement for <meshStandardMaterial />.
 * Usage:
 *   <mesh>
 *     <boxGeometry />
 *     <ConcreteMaterial tileScale={0.05} darkness={0.1} />
 *   </mesh>
 */
export default function ConcreteMaterial({ tileScale = 0.04, darkness = 0.0 }) {
  const matRef = useRef()

  // Advance time uniform (for potential animated effects)
  useFrame(({ clock }) => {
    if (matRef.current) matRef.current.uTime = clock.getElapsedTime()
  })

  return (
    <concreteMaterialImpl
      ref={matRef}
      uTileScale={tileScale}
      uDarkness={darkness}
      attach="material"
    />
  )
}
