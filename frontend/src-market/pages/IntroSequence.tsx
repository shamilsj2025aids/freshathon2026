import { useEffect, useMemo, useRef, useState } from 'react';
import { motion, useScroll, useTransform } from 'framer-motion';

const IntroSequence = ({ onComplete }: { onComplete: () => void }) => {
    const outerRef = useRef<HTMLDivElement>(null);
    const solarRef = useRef<HTMLDivElement>(null);
    const completionTriggeredRef = useRef(false);
    const [oPosition, setOPosition] = useState<{ x: number; y: number }>({ x: 0, y: 0 });

    const starField = useMemo(
        () =>
            Array.from({ length: 200 }).map(() => ({
                left: `${Math.random() * 100}%`,
                top: `${Math.random() * 100}%`,
                size: `${0.5 + Math.random() * 2}px`,
                opacity: 0.3 + Math.random() * 0.7,
            })),
        [],
    );

    // Track scroll inside our own div, not the window
    const { scrollYProgress } = useScroll({ container: outerRef });

    const welcomeOpacity = useTransform(scrollYProgress, [0, 0.08, 0.18, 0.28], [0, 1, 1, 0]);
    const welcomeY = useTransform(scrollYProgress, [0, 0.08], [30, 0]);

    const solarScale = useTransform(scrollYProgress, [0.1, 0.65], [1, 28]);
    const solarOpacity = useTransform(scrollYProgress, [0, 0.08, 0.55, 0.72], [0, 1, 1, 0]);
    const solarY = useTransform(scrollYProgress, [0, 0.1], [0, 0]);

    const oScale = useTransform(scrollYProgress, [0.45, 0.75], [1, 60]);
    const oOpacity = useTransform(scrollYProgress, [0.42, 0.5, 0.7, 0.78], [0, 1, 1, 0]);

    const solarSystemOpacity = useTransform(scrollYProgress, [0.55, 0.7], [0, 1]);
    const starfieldOpacity = useTransform(scrollYProgress, [0.4, 0.65], [1, 0]);
    const overlayOpacity = useTransform(scrollYProgress, [0, 0.01, 0.72, 0.88], [0, 0, 1, 0]);
    const scrollHintOpacity = useTransform(scrollYProgress, [0, 0.05], [1, 0]);

    useEffect(() => {
        let unsubscribe: (() => void) | undefined;
        const attachTimer = window.setTimeout(() => {
            unsubscribe = scrollYProgress.on('change', (v) => {
                const hasScrolled = (outerRef.current?.scrollTop ?? 0) > 0;
                if (v >= 0.95 && hasScrolled && !completionTriggeredRef.current) {
                    completionTriggeredRef.current = true;
                    setTimeout(onComplete, 400);
                }
            });
        }, 500);

        return () => {
            window.clearTimeout(attachTimer);
            unsubscribe?.();
        };
    }, [scrollYProgress, onComplete]);

    useEffect(() => {
        const timer = window.setTimeout(() => {
            const rect = solarRef.current?.getBoundingClientRect();
            if (!rect) {
                return;
            }

            const oX = rect.left + (rect.width / 5) * 1.5;
            const oY = rect.top + rect.height / 2;
            setOPosition({ x: oX, y: oY });
        }, 100);

        return () => window.clearTimeout(timer);
    }, []);

    return (
        // Outer: fills viewport, clips overflow, THIS is the scroll container
        <div
            ref={outerRef}
            style={{
                position: 'fixed',
                inset: 0,
                overflowY: 'scroll',
                background: 'transparent',
                zIndex: 9999,
            }}
        >
            {/* Inner: tall content so there's something to scroll */}
            <div style={{ height: '600vh', position: 'relative', background: 'transparent' }}>
                {/* Sticky panel — stays in view as user scrolls */}
                <div
                    style={{
                        position: 'sticky',
                        top: 0,
                        height: '100vh',
                        width: '100%',
                        background: 'transparent',
                        overflow: 'hidden',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                    }}
                >
                    <motion.div
                        style={{
                            position: 'absolute',
                            inset: 0,
                            zIndex: 1,
                            background: '#000000',
                            opacity: starfieldOpacity,
                        }}
                    >
                        {starField.map((star, i) => (
                            <div
                                key={i}
                                style={{
                                    position: 'absolute',
                                    left: star.left,
                                    top: star.top,
                                    width: star.size,
                                    height: star.size,
                                    borderRadius: '50%',
                                    background: '#ffffff',
                                    opacity: star.opacity,
                                }}
                            />
                        ))}
                    </motion.div>

                    {/* Welcome to */}
                    <motion.div
                        style={{
                            position: 'absolute',
                            top: '28%',
                            left: '50%',
                            x: '-50%',
                            opacity: welcomeOpacity,
                            y: welcomeY,
                            zIndex: 10,
                            textAlign: 'center',
                            fontFamily: 'JetBrains Mono, monospace',
                            fontSize: '1.1rem',
                            letterSpacing: '0.4em',
                            textTransform: 'uppercase',
                            color: 'rgba(255,255,255,0.7)',
                            whiteSpace: 'nowrap',
                        }}
                    >
                        Welcome to
                    </motion.div>

                    {/* SOLAR */}
                    <motion.div
                        ref={solarRef}
                        style={{
                            position: 'absolute',
                            top: '50%',
                            left: '50%',
                            x: '-50%',
                            marginTop: '-0.5em',
                            scale: solarScale,
                            opacity: solarOpacity,
                            zIndex: 10,
                            transformOrigin: '28% 50%',
                            fontFamily: 'Woodblock, sans-serif',
                            fontSize: 'clamp(80px, 18vw, 200px)',
                            fontWeight: 700,
                            letterSpacing: '0.02em',
                            color: '#EDCE03',
                            textTransform: 'uppercase',
                            lineHeight: 1,
                            whiteSpace: 'nowrap',
                            textShadow: `
                                4px 4px 0px rgba(0,0,0,0.8),
                                8px 8px 0px rgba(0,0,0,0.4),
                                0 0 80px rgba(237,206,3,0.3)
                            `,
                            skewX: -4,
                        }}
                    >
                        SOLAR
                    </motion.div>

                    {/* O portal */}
                    <motion.div
                        style={{
                            position: 'fixed',
                            top: oPosition.y,
                            left: oPosition.x,
                            width: '1px',
                            height: '1px',
                            scale: oScale,
                            opacity: oOpacity,
                            zIndex: 8,
                            transformOrigin: 'center center',
                        }}
                    >
                        <div
                            style={{
                                width: '160px',
                                height: '160px',
                                borderRadius: '50%',
                                transform: 'translate(-50%, -50%)',
                                overflow: 'hidden',
                                position: 'relative',
                            }}
                        >
                            <motion.div
                                style={{
                                    position: 'absolute',
                                    inset: 0,
                                    opacity: solarSystemOpacity,
                                    background: `radial-gradient(circle at 30% 40%,
                                        rgba(255,150,50,0.8) 0%,
                                        rgba(255,100,20,0.5) 25%,
                                        rgba(10,5,30,0.95) 65%
                                    )`,
                                }}
                            >
                                <div
                                    style={{
                                        position: 'absolute',
                                        top: '35%',
                                        left: '42%',
                                        width: '30px',
                                        height: '30px',
                                        borderRadius: '50%',
                                        background: 'radial-gradient(circle, #FFF5CC, #FF8800)',
                                        boxShadow: '0 0 20px #FF8800, 0 0 40px rgba(255,136,0,0.5)',
                                        transform: 'translate(-50%, -50%)',
                                    }}
                                />
                            </motion.div>
                        </div>
                    </motion.div>

                    {/* Dark overlay */}
                    <motion.div
                        style={{
                            position: 'absolute',
                            inset: 0,
                            background: '#000000',
                            opacity: overlayOpacity,
                            zIndex: 20,
                            pointerEvents: 'none',
                        }}
                    />

                    {/* Skip button */}
                    <button
                        type="button"
                        onClick={onComplete}
                        style={{
                            position: 'absolute',
                            bottom: '2rem',
                            right: '2rem',
                            zIndex: 30,
                            fontFamily: 'JetBrains Mono, monospace',
                            fontSize: '0.7rem',
                            letterSpacing: '0.22em',
                            textTransform: 'uppercase',
                            color: 'rgba(255,255,255,0.3)',
                            background: 'transparent',
                            border: 'none',
                            cursor: 'pointer',
                            padding: 0,
                        }}
                    >
                        SKIP →
                    </button>

                    {/* Scroll hint */}
                    <motion.div
                        style={{
                            position: 'absolute',
                            bottom: '2rem',
                            left: '50%',
                            x: '-50%',
                            fontFamily: 'JetBrains Mono',
                            fontSize: '0.65rem',
                            letterSpacing: '0.3em',
                            color: 'rgba(255,255,255,0.3)',
                            opacity: scrollHintOpacity,
                            zIndex: 30,
                        }}
                    >
                        SCROLL TO ENTER
                    </motion.div>
                </div>
            </div>
        </div>
    );
};

export default IntroSequence;
