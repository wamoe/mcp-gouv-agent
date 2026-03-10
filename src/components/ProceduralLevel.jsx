import { useMemo } from 'react'
import ConcreteMaterial from './ConcreteMaterial.jsx'

// ─── Seeded PRNG (Mulberry32) ─────────────────────────────────────────────────

function mulberry32(seed) {
  let s = seed >>> 0
  return function () {
    s += 0x6d2b79f5
    let t = s
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

// ─── Procedural layout algorithm ─────────────────────────────────────────────

/**
 * generateLayout — produces a list of rooms and corridors.
 *
 * Algorithm (corridor-first layout):
 *  1. Place a "seed" room at origin.
 *  2. For each subsequent room, pick one of four cardinal directions.
 *  3. Extend a thin walkway in that direction, then place a new giant cube.
 *
 * Returns: { rooms: RoomDesc[], corridors: CorridorDesc[] }
 *
 * RoomDesc    = { x, y, z, w, h, d }   (centre + half-extents)
 * CorridorDesc = { x, y, z, length, axis, width, height }
 */
function generateLayout(seed, count) {
  const rand   = mulberry32(seed)
  const rooms  = []
  const corridors = []

  // Starting room
  rooms.push({
    x: 0, y: 0, z: 0,
    w: randRange(rand, 8, 20),
    h: randRange(rand, 6, 14),
    d: randRange(rand, 8, 20),
  })

  for (let i = 1; i < count; i++) {
    const parent  = rooms[Math.floor(rand() * rooms.length)]
    const axis    = rand() < 0.5 ? 'x' : 'z'        // corridor runs on X or Z
    const dir     = rand() < 0.5 ? 1 : -1            // positive or negative

    const roomW   = randRange(rand, 10, 26)
    const roomH   = randRange(rand, 8, 20)
    const roomD   = randRange(rand, 10, 26)

    // Corridor dimensions
    const corW    = randRange(rand, 1.2, 2.5)   // width  (narrow!)
    const corH    = randRange(rand, 2.0, 3.5)   // height
    const corLen  = randRange(rand, 15, 50)     // length

    // The corridor starts at the parent room face and ends at the new room face
    const parentHalfAxis = axis === 'x' ? parent.w : parent.d
    const newHalfAxis    = axis === 'x' ? roomW    : roomD

    const corStart = (axis === 'x' ? parent.x : parent.z) + dir * parentHalfAxis
    const newCentre = corStart + dir * (corLen + newHalfAxis)

    const corCentreAxis = corStart + dir * corLen * 0.5

    // Corridor centre world position
    const corX = axis === 'x' ? corCentreAxis : parent.x + (rand() - 0.5) * 4
    const corZ = axis === 'z' ? corCentreAxis : parent.z + (rand() - 0.5) * 4

    // Vertical offset — rooms can be at different heights (vertiginous!)
    const yOff = (rand() - 0.5) * 6

    const newRoom = {
      x: axis === 'x' ? newCentre : parent.x + (rand() - 0.5) * 4,
      y: parent.y + yOff,
      z: axis === 'z' ? newCentre : parent.z + (rand() - 0.5) * 4,
      w: roomW,
      h: roomH,
      d: roomD,
    }

    // Corridor Y is the average of both room floors
    const corY = (parent.y + newRoom.y) * 0.5

    corridors.push({
      x:      corX,
      y:      corY,
      z:      corZ,
      length: corLen,
      axis,
      width:  corW,
      height: corH,
    })

    rooms.push(newRoom)
  }

  return { rooms, corridors }
}

function randRange(rand, min, max) {
  return min + rand() * (max - min)
}

// ─── React component ──────────────────────────────────────────────────────────

/**
 * ProceduralLevel — renders the megastructure.
 *
 * Props:
 *  seed      — integer seed for the PRNG layout generator
 *  roomCount — number of rooms to generate (default 12)
 */
export default function ProceduralLevel({ seed = 42, roomCount = 12 }) {
  const { rooms, corridors } = useMemo(
    () => generateLayout(seed, roomCount),
    [seed, roomCount]
  )

  return (
    <group>
      {/* ── Rooms: huge hollow cuboid shells ── */}
      {rooms.map((r, i) => (
        <RoomShell key={`room-${i}`} room={r} />
      ))}

      {/* ── Corridors: thin walkways bridging rooms ── */}
      {corridors.map((c, i) => (
        <Corridor key={`cor-${i}`} cor={c} />
      ))}
    </group>
  )
}

// ─── Room shell (floor + ceiling + 4 walls as separate thin boxes) ───────────

function RoomShell({ room: r }) {
  const WALL_T = 0.5  // wall thickness

  return (
    <group position={[r.x, r.y, r.z]}>
      {/* Floor */}
      <mesh receiveShadow position={[0, -r.h, 0]}>
        <boxGeometry args={[r.w * 2, WALL_T, r.d * 2]} />
        <ConcreteMaterial tileScale={0.04} />
      </mesh>

      {/* Ceiling */}
      <mesh receiveShadow position={[0, r.h, 0]}>
        <boxGeometry args={[r.w * 2, WALL_T, r.d * 2]} />
        <ConcreteMaterial tileScale={0.04} darkness={0.25} />
      </mesh>

      {/* Wall +X */}
      <mesh castShadow receiveShadow position={[r.w, 0, 0]}>
        <boxGeometry args={[WALL_T, r.h * 2, r.d * 2]} />
        <ConcreteMaterial tileScale={0.04} darkness={0.05} />
      </mesh>

      {/* Wall −X */}
      <mesh castShadow receiveShadow position={[-r.w, 0, 0]}>
        <boxGeometry args={[WALL_T, r.h * 2, r.d * 2]} />
        <ConcreteMaterial tileScale={0.04} darkness={0.05} />
      </mesh>

      {/* Wall +Z */}
      <mesh castShadow receiveShadow position={[0, 0, r.d]}>
        <boxGeometry args={[r.w * 2, r.h * 2, WALL_T]} />
        <ConcreteMaterial tileScale={0.04} darkness={0.10} />
      </mesh>

      {/* Wall −Z */}
      <mesh castShadow receiveShadow position={[0, 0, -r.d]}>
        <boxGeometry args={[r.w * 2, r.h * 2, WALL_T]} />
        <ConcreteMaterial tileScale={0.04} darkness={0.10} />
      </mesh>

      {/* Structural pillars in the corners — cyclopean brutalist detail */}
      {[[-1, -1], [-1, 1], [1, -1], [1, 1]].map(([sx, sz], pi) => (
        <mesh
          key={pi}
          castShadow
          receiveShadow
          position={[sx * (r.w - 1), 0, sz * (r.d - 1)]}
        >
          <boxGeometry args={[1.5, r.h * 2, 1.5]} />
          <ConcreteMaterial tileScale={0.06} darkness={0.15} />
        </mesh>
      ))}
    </group>
  )
}

// ─── Corridor: a thin tube with floor, ceiling and two side walls ─────────────

function Corridor({ cor }) {
  const { x, y, z, length, axis, width, height } = cor
  const WALL_T = 0.3
  const rotY   = axis === 'z' ? 0 : Math.PI * 0.5   // rotate so length runs along axis

  return (
    <group position={[x, y, z]} rotation={[0, rotY, 0]}>
      {/* Floor strip */}
      <mesh receiveShadow position={[0, -height * 0.5, 0]}>
        <boxGeometry args={[width, WALL_T, length]} />
        <ConcreteMaterial tileScale={0.05} />
      </mesh>

      {/* Ceiling strip */}
      <mesh receiveShadow position={[0, height * 0.5, 0]}>
        <boxGeometry args={[width, WALL_T, length]} />
        <ConcreteMaterial tileScale={0.05} darkness={0.2} />
      </mesh>

      {/* Left wall */}
      <mesh castShadow receiveShadow position={[-width * 0.5, 0, 0]}>
        <boxGeometry args={[WALL_T, height, length]} />
        <ConcreteMaterial tileScale={0.05} darkness={0.08} />
      </mesh>

      {/* Right wall */}
      <mesh castShadow receiveShadow position={[width * 0.5, 0, 0]}>
        <boxGeometry args={[WALL_T, height, length]} />
        <ConcreteMaterial tileScale={0.05} darkness={0.08} />
      </mesh>
    </group>
  )
}
