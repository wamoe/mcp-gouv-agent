// Concrete shader — vertex stage
// Passes UV, world position and normal to the fragment shader.

varying vec2 vUv;
varying vec3 vWorldPos;
varying vec3 vNormal;

void main() {
  vUv       = uv;
  vWorldPos = (modelMatrix * vec4(position, 1.0)).xyz;
  vNormal   = normalize(normalMatrix * normal);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
