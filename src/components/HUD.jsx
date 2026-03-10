import { useState, useEffect } from 'react'

/**
 * HUD — minimal 2-D overlay rendered outside the Three.js canvas.
 *
 * Shows:
 *  • Crosshair (dot in centre)
 *  • Control legend (fade out after first pointer-lock)
 */
export default function HUD() {
  const [showHelp, setShowHelp] = useState(true)

  useEffect(() => {
    const hide = () => {
      if (document.pointerLockElement) setShowHelp(false)
    }
    document.addEventListener('pointerlockchange', hide)
    return () => document.removeEventListener('pointerlockchange', hide)
  }, [])

  return (
    <div style={styles.root}>
      {/* Crosshair */}
      <div style={styles.crosshair} />

      {/* Help overlay */}
      {showHelp && (
        <div style={styles.help}>
          <p style={styles.title}>◆ MÉGASTRUCTURE ◆</p>
          <p>Click to capture mouse</p>
          <p>WASD / Arrows — Move</p>
          <p>Mouse         — Look</p>
          <p>Space / E     — Jump</p>
        </div>
      )}

      {/* Atmospheric caption */}
      <div style={styles.caption}>
        <span>BLAME! — prototype v0.1</span>
      </div>
    </div>
  )
}

// ─── Inline styles ────────────────────────────────────────────────────────────

const styles = {
  root: {
    position:      'fixed',
    inset:         0,
    pointerEvents: 'none',
    display:       'flex',
    alignItems:    'center',
    justifyContent:'center',
    fontFamily:    'monospace',
    color:         '#aaa',
    fontSize:      '13px',
  },
  crosshair: {
    position:  'absolute',
    width:     '6px',
    height:    '6px',
    borderRadius: '50%',
    background:'rgba(200,200,200,0.7)',
    boxShadow: '0 0 4px rgba(180,180,255,0.5)',
  },
  help: {
    position:   'absolute',
    bottom:     '80px',
    left:       '50%',
    transform:  'translateX(-50%)',
    textAlign:  'center',
    lineHeight: '1.8',
    background: 'rgba(0,0,0,0.6)',
    padding:    '14px 24px',
    border:     '1px solid #333',
    letterSpacing: '0.08em',
  },
  title: {
    fontSize:    '15px',
    letterSpacing:'0.25em',
    color:       '#ccc',
    marginBottom:'6px',
  },
  caption: {
    position:    'absolute',
    bottom:      '14px',
    right:       '18px',
    fontSize:    '11px',
    color:       '#444',
    letterSpacing:'0.15em',
  },
}
