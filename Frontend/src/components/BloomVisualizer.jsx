import React, { useRef, useEffect } from 'react';

const BloomVisualizer = ({ audioData, color = "120, 119, 198", status = "idle", isDragActive = false, sizeFactor = 1.0, isDragging = false }) => {
    // Ref to track isDragging without stale closures
    const isDraggingRef = useRef(isDragging);
    useEffect(() => {
        isDraggingRef.current = isDragging;
        console.log("DEBUG: BloomVisualizer Mounted - Drag Fix Active. isDragging:", isDragging);
    }, [isDragging]);

    const canvasRef = useRef(null);
    const mouseRef = useRef({ x: 0, y: 0, targetX: 0, targetY: 0 });

    useEffect(() => {
        const handleMouseMove = (e) => {
            mouseRef.current.targetX = (e.clientX / window.innerWidth) * 2 - 1;
            mouseRef.current.targetY = (e.clientY / window.innerHeight) * 2 - 1;
        };
        window.addEventListener('mousemove', handleMouseMove);
        return () => window.removeEventListener('mousemove', handleMouseMove);
    }, []);

    // Helper: Create Sprite
    const createDotSprite = (rgbColor) => {
        const size = 64;
        const half = size / 2;
        const c = document.createElement('canvas');
        c.width = size;
        c.height = size;
        const ctx = c.getContext('2d');

        const grad = ctx.createRadialGradient(half, half, 0, half, half, half);
        grad.addColorStop(0, `rgba(255, 255, 255, 1)`);
        grad.addColorStop(0.15, `rgba(${rgbColor}, 1)`);
        grad.addColorStop(0.3, `rgba(${rgbColor}, 0.2)`);
        grad.addColorStop(0.5, `rgba(${rgbColor}, 0)`);

        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(half, half, half, 0, Math.PI * 2);
        ctx.fill();
        return c;
    };

    // Audio Data Ref
    const latestAudioData = useRef(audioData);
    useEffect(() => {
        latestAudioData.current = audioData;
    }, [audioData]);

    // Main Canvas Logic
    useEffect(() => {
        const canvas = canvasRef.current;
        if (!canvas) return;
        const ctx = canvas.getContext('2d');

        const sprite = createDotSprite(color);
        let animationFrameId;
        let morphFactor = 0;
        let time = 0;

        // --- Classes Definition (Inside Effect for Closure Access to Canvas if needed, but ordered correctly) ---

        // 1. Point3D (Must be defined first)
        class Point3D {
            constructor(baseRadius) {
                this.groupIndex = Math.floor(Math.random() * 3);
                this.baseRadius = baseRadius;
                this.init();
            }

            init() {
                const rBase = this.baseRadius;
                // Sphere Distribution
                const u = Math.random();
                const v = Math.random();
                const theta = 2 * Math.PI * u;
                const phi = Math.acos(2 * v - 1);

                // Bias
                const bias = Math.random() > 0.8 ? 0.3 : 1.0;
                const r = bias * rBase;

                this.sphereX = r * Math.sin(phi) * Math.cos(theta);
                this.sphereY = r * Math.sin(phi) * Math.sin(theta);
                this.sphereZ = r * Math.cos(phi);

                this.x = this.sphereX;
                this.y = this.sphereY;
                this.z = this.sphereZ;
                this.size = Math.random() * 1.5 + 0.5;

                // Assign a random position on the "Rectangle" perimeter for subsequent morphing
                // We'll normalize this later based on canvas size
                this.rectPos = Math.random();
            }

            update(targetMorph, time, intensity, canvasWidth, canvasHeight, sizeFactor, isDragging) {
                let targetX, targetY, targetZ;

                if (isDragging) {
                    // RECTANGLE + ICON MODE (Drag & Drop)
                    // 70% particles form Outer Border, 30% form Inner File Icon

                    const isIconParticle = this.groupIndex === 0; // Use groupIndex (0,1,2) to split roughly 33% 

                    if (isIconParticle) {
                        // DOCUMENT SHAPE - REFINED
                        // Outline: Vertical Rectangle. Detail: Horizontal lines.
                        const docW = canvasHeight * 0.14;
                        const docH = canvasHeight * 0.18;
                        const pos = (this.rectPos + time * 0.05) % 1;

                        if (pos < 0.6) {
                            // DOCUMENT OUTLINE (60% of particles)
                            // Map 0..0.6 to full perimeter traversal
                            const p = pos / 0.6; // 0..1
                            if (p < 0.25) { targetX = (p / 0.25) * 2 * docW - docW; targetY = -docH; } // Top
                            else if (p < 0.5) { targetX = docW; targetY = ((p - 0.25) / 0.25) * 2 * docH - docH; } // Right
                            else if (p < 0.75) { targetX = docW - ((p - 0.5) / 0.25) * 2 * docW; targetY = docH; } // Bottom
                            else { targetX = -docW; targetY = docH - ((p - 0.75) / 0.25) * 2 * docH; } // Left
                        } else {
                            // TEXT LINES (40% of particles)
                            // 3 Lines inside
                            const p = (pos - 0.6) / 0.4; // 0..1
                            const lineW = docW * 0.6;

                            if (p < 0.33) {
                                // Line 1 (Top)
                                const t = p / 0.33;
                                targetX = (t * 2 * lineW) - lineW;
                                targetY = -docH * 0.4;
                            } else if (p < 0.66) {
                                // Line 2 (Mid)
                                const t = (p - 0.33) / 0.33;
                                targetX = (t * 2 * lineW) - lineW;
                                targetY = 0;
                            } else {
                                // Line 3 (Bottom)
                                const t = (p - 0.66) / 0.34;
                                targetX = (t * 2 * lineW) - lineW;
                                targetY = docH * 0.4;
                            }
                        }

                        // PLUS SYMBOL (+) in top-right corner
                        // Position it at top-right of document
                        const plusSize = docH * 0.25;  // Size of the + symbol
                        const plusX = docW * 1.15;  // Right of document
                        const plusY = -docH * 1.05; // Above document

                        // Some particles form a small "+" badge
                        if (pos >= 0.85 && pos < 0.95) {
                            const pPlus = (pos - 0.85) / 0.1; // 0..1

                            if (pPlus < 0.5) {
                                // Horizontal line of +
                                const t = pPlus / 0.5;
                                targetX = plusX + (t * 2 * plusSize - plusSize);
                                targetY = plusY;
                            } else {
                                // Vertical line of +
                                const t = (pPlus - 0.5) / 0.5;
                                targetX = plusX;
                                targetY = plusY + (t * 2 * plusSize - plusSize);
                            }
                        }

                        // Super Tight structure for clarity
                        targetZ = 0;
                        const noise = 0.3;
                        targetX += (Math.random() - 0.5) * noise;
                        targetY += (Math.random() - 0.5) * noise;

                    } else {
                        // OUTER BORDER
                        const w = canvasWidth * 0.45;
                        const h = canvasHeight * 0.45;
                        const pos = (this.rectPos + time * 0.02) % 1;

                        if (pos < 0.25) { targetX = (pos / 0.25) * 2 * w - w; targetY = -h; }
                        else if (pos < 0.5) { targetX = w; targetY = ((pos - 0.25) / 0.25) * 2 * h - h; }
                        else if (pos < 0.75) { targetX = w - ((pos - 0.5) / 0.25) * 2 * w; targetY = h; }
                        else { targetX = -w; targetY = h - ((pos - 0.75) / 0.25) * 2 * h; }

                        const noise = 2.0;
                        targetX += (Math.random() - 0.5) * noise;
                        targetY += (Math.random() - 0.5) * noise;
                        targetZ = (Math.random() - 0.5) * 5;
                    }

                } else if (targetMorph > 0.5) {
                    // DOTS MODE (Thinking)
                    // Spacing Logic:
                    // - Small spheres (<= 1.0): Proportional scaling (0.26 * sizeFactor) works great.
                    // - Large spheres (> 1.0): Linear scaling pushes dots off-screen. We clamp to a safe relative width (0.15 for huge canvas).
                    const spacingMultiplier = sizeFactor > 1.0 ? 0.15 : (0.26 * sizeFactor);
                    const spacing = Math.min(canvasWidth, canvasHeight) * spacingMultiplier;

                    const centerX = (this.groupIndex - 1) * spacing;
                    const waveOffset = this.groupIndex * 1.5;
                    const jump = Math.sin(time * 3 + waveOffset);
                    const lift = jump > 0 ? jump * (spacing * 0.4) : 0;

                    const noise = spacing * 0.12;
                    targetX = centerX + (Math.random() - 0.5) * noise;
                    targetY = -lift + (Math.random() - 0.5) * noise;
                    targetZ = (Math.random() - 0.5) * noise;
                } else {
                    // SPHERE MODE
                    const breath = Math.sin(time * 1.5) * 0.05 + 1; // +/- 5%
                    const audioScale = intensity * 2.5; // High reactivity

                    const scale = breath + audioScale;

                    targetX = this.sphereX * scale;
                    targetY = this.sphereY * scale;
                    targetZ = this.sphereZ * scale;

                    // Rotate
                    const tx = targetX, tz = targetZ;
                    targetX = tx * Math.cos(time * 0.2) - tz * Math.sin(time * 0.2);
                    targetZ = tz * Math.cos(time * 0.2) + tx * Math.sin(time * 0.2);
                }

                const speed = 0.25; // Increased for snappier animations
                this.x += (targetX - this.x) * speed;
                this.y += (targetY - this.y) * speed;
                this.z += (targetZ - this.z) * speed;
            }
        }

        // 2. ParticleSystem (Defined second)
        class ParticleSystem {
            constructor(canvas, sizeFactor) {
                this.canvas = canvas;
                this.sizeFactor = sizeFactor;
                this.particles = [];
                this.numParticles = 120;

                this.resize(canvas.width, canvas.height);
            }

            resize(width, height) {
                this.canvas.width = width;
                this.canvas.height = height;
                // Calculate radius: Base on canvas size, but scaled by sizeFactor (0.3 for sidebar)
                this.radius = Math.min(width, height) * 0.25 * this.sizeFactor;
                this.initParticles();
            }

            initParticles() {
                this.particles = [];
                for (let i = 0; i < this.numParticles; i++) {
                    this.particles.push(new Point3D(this.radius));
                }
            }

            updateAndDraw(morphFactor, time, intensity) {
                // Clear handled by main render loop logic usually, but here we do it in render()
            }
        }

        // Init System
        const system = new ParticleSystem(canvas, sizeFactor);

        // Utils
        const resize = () => {
            const parent = canvas.parentElement;
            if (parent && parent.clientWidth > 0) {
                system.resize(parent.clientWidth, parent.clientHeight);
                console.log("BloomVisualizer: Resized to", parent.clientWidth, parent.clientHeight, "SizeFactor:", sizeFactor);
            } else {
                system.resize(150, 150);
                console.log("BloomVisualizer: Resize Fallback 150x150");
            }
        };

        const observer = new ResizeObserver(() => resize());
        if (canvas.parentElement) observer.observe(canvas.parentElement);
        resize();

        // Render Loop
        const render = () => {
            // Check Drag State from Ref (Fresh value)
            const currentDragging = isDraggingRef.current;

            ctx.clearRect(0, 0, canvas.width, canvas.height);

            time += 0.015;

            // Mouse Smooth
            mouseRef.current.x += (mouseRef.current.targetX - mouseRef.current.x) * 0.1;
            mouseRef.current.y += (mouseRef.current.targetY - mouseRef.current.y) * 0.1;

            const targetEdge = status === 'processing' ? 1 : 0;
            // Very fast morph to dots mode for immediate visual feedback
            const lerpSpeed = (targetEdge > morphFactor) ? 0.5 : 0.03;
            morphFactor += (targetEdge - morphFactor) * lerpSpeed;

            // Audio Intensity
            const currentData = latestAudioData.current;
            let intensity = 0;
            if (currentData && currentData.length > 50) {
                let sum = 0; for (let i = 0; i < 50; i++) sum += currentData[i];
                intensity = (sum / 50) / 255;
            }

            // Draw Particles
            ctx.globalCompositeOperation = 'screen';
            const cx = canvas.width / 2;
            const cy = canvas.height / 2;

            // Base Size scaled by sizeFactor (Clamped so it's not too huge)
            // 12 is base, scaled significantly (2.5x) for large spheres to match presence
            const scaledBaseSize = 12 * (sizeFactor > 1.0 ? 2.5 : 1.0);

            // Rotation matrices from mouse
            // FORCE DISABLE MOUSE INFLUENCE DURING DRAG VIA REF
            const rotX = currentDragging ? 0 : -mouseRef.current.y * 0.3;
            const rotY = currentDragging ? 0 : mouseRef.current.x * 0.3;
            const cosY = Math.cos(rotY), sinY = Math.sin(rotY);
            const cosX = Math.cos(rotX), sinX = Math.sin(rotX);

            for (let i = 0; i < system.particles.length; i++) {
                const p = system.particles[i];
                // Pass currentDragging ref value
                p.update(morphFactor, time, intensity, canvas.width, canvas.height, sizeFactor, currentDragging);

                // 3D Projection
                let x = p.x * cosY - p.z * sinY;
                let z = p.z * cosY + p.x * sinY;
                let y = p.y * cosX - z * sinX;
                z = z * cosX + p.y * sinX;

                const fov = 300;
                const scale = fov / (fov + z);

                if (scale > 0) {
                    const screenX = x * scale + cx;
                    const screenY = y * scale + cy;
                    const drawSize = p.size * scale * scaledBaseSize;

                    // Clean Alpha (No Glow Logic)
                    const alpha = Math.min(1, scale * (0.8 + intensity));

                    ctx.globalAlpha = Math.min(1, alpha);
                    ctx.drawImage(sprite, screenX - drawSize / 2, screenY - drawSize / 2, drawSize, drawSize);
                }
            }
            ctx.globalAlpha = 1.0;
            ctx.globalCompositeOperation = 'source-over';

            animationFrameId = requestAnimationFrame(render);
        };

        render();

        return () => {
            observer.disconnect();
            cancelAnimationFrame(animationFrameId);
        };
    }, [color, status, isDragActive, sizeFactor, isDragging]); // Added isDragging dependency

    return (
        <canvas
            ref={canvasRef}
            className={`w-full h-full pointer-events-none transition-opacity duration-300 ${isDragActive ? 'opacity-0' : 'opacity-100'}`}
        />
    );
};

export default BloomVisualizer;
