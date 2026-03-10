// Concrete shader — fragment stage
// Generates a procedural "striated brutalist concrete" texture using
// a layered Perlin-noise approximation (hash-based value noise) entirely
// on the GPU — no texture maps required.

uniform float uTime;
uniform float uTileScale;   // controls how dense the texture detail is
uniform float uDarkness;    // 0 = full brightness, 1 = very dark

varying vec2 vUv;
varying vec3 vWorldPos;
varying vec3 vNormal;

// ─── Utility ────────────────────────────────────────────────────────────────

// Pseudo-random scalar from a 2-D seed.
float hash(vec2 p) {
  p = fract(p * vec2(127.1, 311.7));
  p += dot(p, p + 19.19);
  return fract(p.x * p.y);
}

// Bilinear value noise [0,1].
float valueNoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  // Smoothstep interpolant
  vec2 u = f * f * (3.0 - 2.0 * f);

  float a = hash(i);
  float b = hash(i + vec2(1.0, 0.0));
  float c = hash(i + vec2(0.0, 1.0));
  float d = hash(i + vec2(1.0, 1.0));

  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

// Fractional Brownian Motion — 5 octaves of layered noise.
float fbm(vec2 p) {
  float value    = 0.0;
  float amplitude = 0.5;
  float frequency = 1.0;
  for (int i = 0; i < 5; i++) {
    value     += amplitude * valueNoise(p * frequency);
    amplitude *= 0.5;
    frequency *= 2.0;
  }
  return value;
}

// ─── Horizontal striation lines (the "cast concrete" mould lines) ────────────

float striations(vec2 uv, float scale) {
  // Horizontal lines with slight waviness driven by noise
  float y      = uv.y * scale;
  float wave   = 0.04 * valueNoise(vec2(uv.x * 3.0, uv.y * 0.8));
  float line   = abs(fract(y + wave) - 0.5);
  // Soft lines via smoothstep
  return smoothstep(0.48, 0.50, line);
}

// ─── Main ────────────────────────────────────────────────────────────────────

void main() {
  // Use world-space XZ (floor) or XY/YZ (walls) for seamless tiling.
  // We blend based on the surface normal so a single material works on
  // both horizontal and vertical geometry.
  vec2 uvFloor = vWorldPos.xz * uTileScale;
  vec2 uvWall  = mix(
    vWorldPos.xy * uTileScale,
    vWorldPos.zy * uTileScale,
    abs(vNormal.x)   // blend between the two wall orientations
  );
  vec2 uv = mix(uvFloor, uvWall, abs(vNormal.y) < 0.8 ? 1.0 : 0.0);

  // Base concrete tone: dark grey with subtle variation
  float base  = 0.28 + 0.12 * fbm(uv * 1.7);

  // Striation lines for the brutalist "concrete shuttering" look
  float stria = striations(uv, 18.0) * 0.18;

  // Micro-detail layer: cracks / pitting
  float micro = fbm(uv * 6.0) * 0.08;

  // Combine
  float c = base - stria + micro;

  // Apply darkness parameter (fog + atmosphere)
  c *= (1.0 - uDarkness);

  // Clamp and output as monochrome (pure grey scale)
  c = clamp(c, 0.0, 1.0);
  gl_FragColor = vec4(c, c, c, 1.0);
}
