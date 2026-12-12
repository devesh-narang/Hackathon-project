import { useEffect, useState, type RefObject } from "react"
import { motion, useReducedMotion } from "motion/react"

import { cn } from "@/lib/utils"

export interface AnimatedBeamProps {
  className?: string
  containerRef: RefObject<HTMLElement | null>
  fromRef: RefObject<HTMLElement | null>
  toRef: RefObject<HTMLElement | null>
  pathColor?: string
  beamColor?: string
  duration?: number
  repeatDelay?: number
}

interface BeamGeometry {
  width: number
  height: number
  startX: number
  startY: number
  endX: number
  endY: number
}

export const AnimatedBeam = ({
  className,
  containerRef,
  fromRef,
  toRef,
  pathColor = "var(--border)",
  beamColor = "var(--text)",
  duration = 0.2,
  repeatDelay = 1.2,
}: AnimatedBeamProps) => {
  const [geometry, setGeometry] = useState<BeamGeometry | null>(null)
  const shouldReduceMotion = useReducedMotion()

  useEffect(() => {
    const updateGeometry = () => {
      const container = containerRef.current
      const from = fromRef.current
      const to = toRef.current
      if (!container || !from || !to) return

      const containerRect = container.getBoundingClientRect()
      const fromRect = from.getBoundingClientRect()
      const toRect = to.getBoundingClientRect()

      setGeometry({
        width: containerRect.width,
        height: containerRect.height,
        startX: fromRect.left - containerRect.left + fromRect.width / 2,
        startY: fromRect.top - containerRect.top + fromRect.height / 2,
        endX: toRect.left - containerRect.left + toRect.width / 2,
        endY: toRect.top - containerRect.top + toRect.height / 2,
      })
    }

    const observed = [containerRef.current, fromRef.current, toRef.current].filter(
      (element): element is HTMLElement => element !== null,
    )
    const observer =
      typeof ResizeObserver === "undefined"
        ? null
        : new ResizeObserver(updateGeometry)

    observed.forEach((element) => observer?.observe(element))
    window.addEventListener("resize", updateGeometry)
    updateGeometry()

    return () => {
      observer?.disconnect()
      window.removeEventListener("resize", updateGeometry)
    }
  }, [containerRef, fromRef, toRef])

  if (!geometry) return null

  const deltaX = geometry.endX - geometry.startX
  const deltaY = geometry.endY - geometry.startY
  const path = `M ${geometry.startX},${geometry.startY} L ${geometry.endX},${geometry.endY}`
  const transitionDuration = Math.min(Math.max(duration, 0.15), 0.25)

  return (
    <>
      <svg
        aria-hidden="true"
        fill="none"
        width={geometry.width}
        height={geometry.height}
        className={cn("pointer-events-none absolute inset-0 z-0", className)}
        viewBox={`0 0 ${geometry.width} ${geometry.height}`}
      >
        <path
          d={path}
          stroke={pathColor}
          strokeWidth="1.5"
          strokeLinecap="round"
        />
      </svg>
      {!shouldReduceMotion && (
        <motion.div
          aria-hidden="true"
          className="pointer-events-none absolute z-[1] h-[3px] w-6 rounded-full"
          style={{
            left: geometry.startX - 12,
            top: geometry.startY - 1.5,
            backgroundColor: beamColor,
          }}
          initial={{ opacity: 0.2 }}
          animate={{
            x: [0, deltaX],
            y: [0, deltaY],
            opacity: [0.2, 1, 0.2],
          }}
          transition={{
            duration: transitionDuration,
            ease: "linear",
            repeat: Infinity,
            repeatDelay,
          }}
        />
      )}
    </>
  )
}
