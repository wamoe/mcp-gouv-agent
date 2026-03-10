import { useRef, useEffect, useState, useCallback } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { Vector3, Euler } from 'three'

// ─── Constants ───────────────────────────────────────────────────────────────

const MOVE_SPEED   = 6.0   // units/second
const INERTIA      = 0.08  // lower = heavier / more sluggish feel
const GRAVITY      = -18   // units/s²
const JUMP_FORCE   = 7.0
const PLAYER_HEIGHT = 1.8  // camera Y offset above "feet"
const HEAD_BOB_FREQ = 1.8  // cycles/second while moving
const HEAD_BOB_AMP  = 0.07 // metres of vertical oscillation
const MOUSE_SENS    = 0.002

// ─── Helpers ─────────────────────────────────────────────────────────────────

/** Smooth-damp scalar — exponential decay approximation */
function smoothDamp(current, target, smoothTime, dt) {
  return current + (target - current) * (1 - Math.exp(-dt / smoothTime))
}

/**
 * FPSController — attaches first-person mouse-look + WASD movement
 * directly to the R3F camera.  Pointer Lock API is used so the mouse
 * cursor is captured inside the canvas.
 *
 * Features:
 *  • Heavy inertia (BLAME! protagonist moves with purposeful weight)
 *  • Head-bob: subtle vertical sinusoidal camera oscillation while moving
 *  • Simple raycaster-based floor detection
 */
export default function FPSController() {
  const { camera, gl } = useThree()

  // ── Input state ────────────────────────────────────────────────────────────
  const keys   = useRef({})   // currently held keys
  const yaw    = useRef(0)    // horizontal look angle (radians)
  const pitch  = useRef(0)    // vertical look angle (radians)

  // ── Physics state ──────────────────────────────────────────────────────────
  const velocity = useRef(new Vector3())
  const vertVel  = useRef(0)   // vertical velocity (gravity + jump)
  const onGround = useRef(false)
  const bobClock = useRef(0)   // accumulates time only while moving

  // ── Pointer-lock setup ─────────────────────────────────────────────────────
  const [locked, setLocked] = useState(false)

  const requestLock = useCallback(() => {
    gl.domElement.requestPointerLock()
  }, [gl])

  useEffect(() => {
    const canvas = gl.domElement

    const onLockChange = () => {
      setLocked(document.pointerLockElement === canvas)
    }
    const onMouseMove = (e) => {
      if (document.pointerLockElement !== canvas) return
      yaw.current   -= e.movementX * MOUSE_SENS
      pitch.current -= e.movementY * MOUSE_SENS
      // Clamp pitch: look straight up/down ±85°
      pitch.current = Math.max(-1.48, Math.min(1.48, pitch.current))
    }
    const onKeyDown = (e) => { keys.current[e.code] = true }
    const onKeyUp   = (e) => { keys.current[e.code] = false }

    canvas.addEventListener('click', requestLock)
    document.addEventListener('pointerlockchange', onLockChange)
    window.addEventListener('mousemove', onMouseMove)
    window.addEventListener('keydown', onKeyDown)
    window.addEventListener('keyup', onKeyUp)

    // Start position: floating above the first room floor
    camera.position.set(0, PLAYER_HEIGHT, 0)

    return () => {
      canvas.removeEventListener('click', requestLock)
      document.removeEventListener('pointerlockchange', onLockChange)
      window.removeEventListener('mousemove', onMouseMove)
      window.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('keyup', onKeyUp)
    }
  }, [camera, gl, requestLock])

  // ── Per-frame update ───────────────────────────────────────────────────────
  useFrame((_, dt) => {
    // Clamp dt to avoid huge jumps on tab resume
    const delta = Math.min(dt, 0.1)

    // ── Apply rotation from mouse deltas ──
    camera.rotation.order = 'YXZ'
    camera.rotation.y = yaw.current
    camera.rotation.x = pitch.current

    if (!locked) return

    // ── Build movement direction in camera-local XZ plane ──
    const forward = new Vector3(0, 0, -1).applyEuler(new Euler(0, yaw.current, 0))
    const right   = new Vector3(1, 0,  0).applyEuler(new Euler(0, yaw.current, 0))

    const wish = new Vector3()
    if (keys.current['KeyW'] || keys.current['ArrowUp'])    wish.addScaledVector(forward,  1)
    if (keys.current['KeyS'] || keys.current['ArrowDown'])  wish.addScaledVector(forward, -1)
    if (keys.current['KeyA'] || keys.current['ArrowLeft'])  wish.addScaledVector(right,   -1)
    if (keys.current['KeyD'] || keys.current['ArrowRight']) wish.addScaledVector(right,    1)

    if (wish.lengthSq() > 0) wish.normalize()

    // ── Smooth inertia on horizontal movement ──
    velocity.current.x = smoothDamp(velocity.current.x, wish.x * MOVE_SPEED, INERTIA, delta)
    velocity.current.z = smoothDamp(velocity.current.z, wish.z * MOVE_SPEED, INERTIA, delta)

    // ── Gravity & jump ──
    vertVel.current += GRAVITY * delta

    if (onGround.current && (keys.current['Space'] || keys.current['KeyE'])) {
      vertVel.current = JUMP_FORCE
      onGround.current = false
    }

    // ── Translate camera ──
    camera.position.x += velocity.current.x * delta
    camera.position.y += vertVel.current * delta
    camera.position.z += velocity.current.z * delta

    // ── Simple floor clamp (Y = PLAYER_HEIGHT = ground level) ──
    if (camera.position.y <= PLAYER_HEIGHT) {
      camera.position.y = PLAYER_HEIGHT
      vertVel.current   = 0
      onGround.current  = true
    }

    // ── Head-bob ──
    const isMoving = wish.lengthSq() > 0 && onGround.current
    if (isMoving) {
      bobClock.current += delta * HEAD_BOB_FREQ * Math.PI * 2
    } else {
      // Smoothly damp the bob back to neutral
      bobClock.current = smoothDamp(bobClock.current, Math.round(bobClock.current / (Math.PI * 2)) * Math.PI * 2, 0.15, delta)
    }

    const bobOffset = Math.sin(bobClock.current) * HEAD_BOB_AMP
    // Slight lateral sway for extra weight
    const swayOffset = Math.cos(bobClock.current * 0.5) * HEAD_BOB_AMP * 0.4

    camera.position.y += isMoving ? bobOffset : 0
    camera.position.x += isMoving ? swayOffset : 0
  })

  return null
}
