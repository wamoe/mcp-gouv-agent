import { EffectComposer, Bloom, Noise, Vignette, DotScreen } from '@react-three/postprocessing'
import { BlendFunction } from 'postprocessing'

/**
 * Effects — full-screen post-processing stack.
 *
 * Stack (applied in order):
 *  1. Bloom     — slight glow on bright edges (metallic sheen)
 *  2. Noise     — film-grain to break up flat grey surfaces
 *  3. DotScreen — subtle halftone for the "manga print" look
 *  4. Vignette  — darkens edges for tunnel-vision dread
 */
export default function Effects() {
  return (
    <EffectComposer>
      {/* ── Bloom: subtle, keeps the palette monochromatic ── */}
      <Bloom
        intensity={0.35}
        luminanceThreshold={0.55}
        luminanceSmoothing={0.9}
        blendFunction={BlendFunction.ADD}
      />

      {/* ── Film grain: 35 mm industrial texture ── */}
      <Noise
        opacity={0.18}
        blendFunction={BlendFunction.OVERLAY}
      />

      {/*
       * ── Dot screen: manga raster / halftone overlay ──
       * Low opacity so it reads as texture-depth rather than obvious dots.
       */}
      <DotScreen
        scale={1.0}
        angle={Math.PI / 4}
        blendFunction={BlendFunction.OVERLAY}
        opacity={0.08}
      />

      {/* ── Vignette: psychological narrowing of field of view ── */}
      <Vignette
        eskil={false}
        offset={0.3}
        darkness={0.9}
      />
    </EffectComposer>
  )
}
