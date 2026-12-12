import { useEffect, useRef, useState } from "react"
import { motion, useReducedMotion } from "motion/react"

import { cn } from "@/lib/utils"

interface BorderBeamProps {
  className?: string
  color?: string
  duration?: number
  repeatDelay?: number
}

const BEAM_WIDTH = 36
const BEAM_DURATION = 0.2

export const BorderBeam = ({
  className,
  color = "var(--border)",
  duration = 0.2,
  repeatDelay = 0.8,
}: BorderBeamProps) => {
  const beamRef = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ width: 0, height: 0 })
  const shouldReduceMotion = useReducedMotion()

  useEffect(() => {
    const container = beamRef.current?.parentElement
    if (!container) return

    const updateSize = () => {
      setSize({ width: container.clientWidth, height: container.clientHeight })
    }

    const observer =
      typeof ResizeObserver === "undefined"
        ? null
        : new ResizeObserver(updateSize)
    observer?.observe(container)
    window.addEventListener("resize", updateSize)
    updateSize()

    return () => {
      observer?.disconnect()
      window.removeEventListener("resize", updateSize)
    }
  }, [])

  if (shouldReduceMotion) return null

  const canAnimate = size.width > BEAM_WIDTH && size.height > BEAM_WIDTH
  const horizontalTravel = size.width - BEAM_WIDTH
  const verticalTravel = size.height - BEAM_WIDTH
  const edges = canAnimate
    ? [
        {
          className: "h-[2px] w-9",
          left: 0,
          top: 0,
          x: [0, horizontalTravel],
          y: [0, 0],
        },
        {
          className: "h-9 w-[2px]",
          left: size.width - 2,
          top: 0,
          x: [0, 0],
          y: [0, verticalTravel],
        },
        {
          className: "h-[2px] w-9",
          left: horizontalTravel,
          top: size.height - 2,
          x: [0, -horizontalTravel],
          y: [0, 0],
        },
        {
          className: "h-9 w-[2px]",
          left: 0,
          top: verticalTravel,
          x: [0, 0],
          y: [0, -verticalTravel],
        },
      ]
    : []

  return (
    <div
      ref={beamRef}
      aria-hidden="true"
      data-slot="border-beam"
      className={cn(
        "pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit]",
        className,
      )}
    >
      {edges.map((edge, index) => (
        <motion.div
          key={edge.className + index}
          className={cn("absolute", edge.className)}
          style={{ left: edge.left, top: edge.top, backgroundColor: color }}
          initial={{ opacity: 0.2 }}
          animate={{ x: edge.x, y: edge.y, opacity: [0.2, 1, 0.2] }}
          transition={{
            duration: Math.min(Math.max(duration, 0.15), 0.25),
            delay: index * BEAM_DURATION,
            ease: "linear",
            repeat: Infinity,
            repeatDelay,
          }}
        />
      ))}
    </div>
  )
}
