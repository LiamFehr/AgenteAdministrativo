import React, { useState, useEffect, useRef } from 'react';
import { Mic, Settings as SettingsIcon, Send, FileText, Plus, Menu, X } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import BloomVisualizer from './BloomVisualizer';
import SettingsPanel from './SettingsPanel';

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || "http://localhost:8001/api/v1";

const ChatLayout = () => {
    // UI State
    const [messages, setMessages] = useState([]);
    const [status, setStatus] = useState('idle');
    const [input, setInput] = useState('');
    const [isSettingsOpen, setIsSettingsOpen] = useState(false);
    const [isSidebarOpen, setIsSidebarOpen] = useState(true);
    const [isDragging, setIsDragging] = useState(false);
    const [attachedFile, setAttachedFile] = useState(null);

    // Preferences
    const [soulColor, setSoulColor] = useState("120, 119, 198");
    const [voiceSpeed, setVoiceSpeed] = useState(1.0);
    const [conversationId, setConversationId] = useState(null);

    // Audio State
    const [audioData, setAudioData] = useState(new Uint8Array(0));

    // Refs
    const audioContextRef = useRef(null);
    const analyserRef = useRef(null);
    const audioElRef = useRef(new Audio());
    const messagesEndRef = useRef(null);
    const lastMessageRef = useRef(null);

    // Derive state that's used in effects
    // Welcome mode persists until first ASSISTANT response (not just user message)
    const hasAssistantMessage = messages.some(m => m.role === 'assistant');
    const isWelcome = !hasAssistantMessage;
    const lastAssistantIndex = messages.map(m => m.role).lastIndexOf('assistant');

    // Scroll to bottom
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages]);

    // Debug: Monitor status changes
    useEffect(() => {
        console.log('Status changed:', { status, isWelcome, hasAssistantMessage, messagesCount: messages.length });
    }, [status, isWelcome]);


    // --- Audio setup ---
    const initAudioContext = () => {
        if (!audioContextRef.current) {
            const AudioContext = window.AudioContext || window.webkitAudioContext;
            const ctx = new AudioContext();
            const analyser = ctx.createAnalyser();
            analyser.fftSize = 256;
            audioContextRef.current = ctx;
            analyserRef.current = analyser;
            try {
                const track = ctx.createMediaElementSource(audioElRef.current);
                track.connect(analyser);
                analyser.connect(ctx.destination);
            } catch (e) { /* Already connected */ }
            const update = () => {
                if (!analyserRef.current) return;
                const dataArray = new Uint8Array(analyserRef.current.frequencyBinCount);
                analyserRef.current.getByteFrequencyData(dataArray);
                setAudioData(dataArray);
                requestAnimationFrame(update);
            };
            update();
        } else if (audioContextRef.current.state === 'suspended') {
            audioContextRef.current.resume();
        }
    };

    // --- File Upload ---
    const uploadFile = async (file) => {
        const formData = new FormData();
        formData.append('file', file);
        try {
            const res = await fetch(`${BACKEND_URL}/upload-temp`, {
                method: 'POST',
                body: formData
            });
            if (!res.ok) throw new Error("Upload Failed");
            return await res.json();
        } catch (error) {
            console.error(error);
            return null;
        }
    };

    // --- Chat Logic ---
    const handleSend = async () => {
        if (!input.trim() && !attachedFile) return;

        // 1. Initialize Audio Context & Play Silence to unlock Autoplay Policy
        initAudioContext();
        try {
            audioElRef.current.src = "";
            if (audioElRef.current.paused) {
                // audioElRef.current.play().catch(() => {});
            }
        } catch (e) { console.error("Audio unlock failed", e); }

        const currentFile = attachedFile;
        const currentInput = input;

        setInput('');
        setAttachedFile(null);
        setStatus('processing');

        const displayContent = currentFile
            ? `${currentInput}\n\n[Archivo adjunto: ${currentFile.name}]`
            : currentInput;

        setMessages(prev => [...prev, { role: 'user', content: displayContent }]);

        try {
            let finalMessage = currentInput;

            if (currentFile) {
                const uploadRes = await uploadFile(currentFile);
                if (uploadRes && uploadRes.file_path) {
                    finalMessage += `\n\n[CONTEXT: User uploaded file '${currentFile.name}' at path '${uploadRes.file_path}'. Use relevant tools to process it.]`;
                } else {
                    setMessages(prev => [...prev, { role: 'system', content: "Error al subir el archivo." }]);
                    setStatus('idle');
                    return;
                }
            }

            const payload = {
                message: finalMessage,
                conversation_id: conversationId,
                voice_enabled: true,
                voice_speed: voiceSpeed,
                voice_quality: 32,
                voice_id: "default"
            };

            const res = await fetch(`${BACKEND_URL}/chat`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await res.json();

            if (data.conversation_id) setConversationId(data.conversation_id);
            // Append message. The new message will be the LAST one, so it gets the sphere.
            setMessages(prev => [...prev, { role: 'assistant', content: data.text }]);

            // IMPORTANT: Keep status='processing' while waiting for audio
            if (data.audio_url && data.audio_url.startsWith('http')) {
                console.log("Audio found, attempting playback:", data.audio_url);
                try {
                    // FORCE RESET
                    audioElRef.current.pause();
                    audioElRef.current.currentTime = 0;
                    audioElRef.current.src = data.audio_url;

                    audioElRef.current.onended = () => {
                        console.log("Audio playback finished");
                        setStatus('idle');
                    };

                    audioElRef.current.onerror = (e) => {
                        console.error("Audio playback ERROR:", e);
                        // Delay idle status so user sees 'processing' dots for a moment instead of instant flicker
                        // setTimeout(() => setStatus('idle'), 1500);
                    };

                    audioElRef.current.onplaying = () => {
                        // Audio actually started producing sound - NOW we move the sphere
                        setStatus('speaking');
                    };

                    const playPromise = audioElRef.current.play();
                    if (playPromise !== undefined) {
                        playPromise
                            .then(_ => {
                                // Promise resolved means playback started or queued, but 'onplaying' is safer for sync
                                // setStatus('speaking'); 
                            })
                            .catch((e) => {
                                console.error("Audio playback promise rejected:", e);
                                // Delay idle status here too
                                // setTimeout(() => setStatus('idle'), 1500);
                            });
                    }
                } catch (e) {
                    console.error("Audio setup error:", e);
                    // Do not force idle on error, wait for potential late playback or manual reset
                    // setTimeout(() => setStatus('idle'), 1500); 
                }
            } else {
                console.log("No audio URL provided in response");
                setStatus('idle');
            }
        } catch (e) {
            console.error("Fetch/Connection error:", e);
            setTimeout(() => setStatus('idle'), 1500);
            setMessages(prev => [...prev, { role: 'system', content: "Error de conexión." }]);
        }
    };

    const handleKeyDown = (e) => {
        if (e.key === 'Enter') handleSend();
    };

    // --- Drag & Drop ---
    // --- Improved Drag & Drop Strategy: Overlay Trap ---
    // We only listen to Window for the START. Once started, a fullscreen overlay handles the rest.

    useEffect(() => {
        const handleWindowDragEnter = (e) => {
            e.preventDefault();
            e.stopPropagation();
            // Only trigger if we aren't already dragging
            if (!isDragging && e.dataTransfer && e.dataTransfer.items && e.dataTransfer.items.length > 0) {
                setIsDragging(true);
            }
        };

        window.addEventListener('dragenter', handleWindowDragEnter);

        return () => {
            window.removeEventListener('dragenter', handleWindowDragEnter);
        };
    }, [isDragging]);

    // Trap Handlers (Attached to the Overlay)
    const handleOverlayDragEnter = (e) => {
        e.preventDefault();
        e.stopPropagation();
    };

    const handleOverlayDragOver = (e) => {
        e.preventDefault();
        e.stopPropagation();
    };

    const handleOverlayDragLeave = (e) => {
        e.preventDefault();
        e.stopPropagation();
        // Since this overlay covers the screen, leaving it means leaving the window.
        // We use relatedTarget check to be essentially sure (it's null when leaving window usually)
        // But even without it, leaving the z-50 overlay usually means exit.
        setIsDragging(false);
    };

    const handleOverlayDrop = (e) => {
        e.preventDefault();
        e.stopPropagation();
        setIsDragging(false);

        const files = e.dataTransfer.files;
        if (files && files.length > 0) {
            setAttachedFile(files[0]);
        }
    };

    const handleOverlayMouseUp = () => {
        setIsDragging(false);
    };

    // FAILSAFE: Auto-reset isDragging after 3 seconds to prevent stuck state
    useEffect(() => {
        if (isDragging) {
            const timeout = setTimeout(() => {
                console.log("⏱️ FAILSAFE: Auto-resetting isDragging after 3s");
                setIsDragging(false);
            }, 3000);

            return () => clearTimeout(timeout);
        }
    }, [isDragging]);



    return (
        <div className="w-full h-[100dvh] bg-[#131314] text-[#E3E3E3] font-sans flex overflow-hidden">

            {/* Sidebar - Hidden during drag for immersive experience */}
            <div className={`${(isSidebarOpen && !isDragging) ? 'w-[280px]' : 'w-0'} bg-[#1E1F20] transition-all duration-300 ease-in-out flex flex-col items-center py-4 border-r border-white/5 overflow-hidden whitespace-nowrap`}>
                <div onClick={() => { setMessages([]); setAttachedFile(null); }} className="cursor-pointer w-[90%] p-3 rounded-full bg-[#282A2C] hover:bg-[#37393B] text-[#E3E3E3] text-sm flex items-center gap-2 transition-colors mb-6 shadow-sm">
                    <Plus size={18} className="text-[#A8C7FA]" />
                    <span className="font-medium font-sans">Nuevo chat</span>
                </div>

                <div className="flex-1 w-full px-4 overflow-y-auto">
                    <p className="text-xs font-medium text-gray-500 mb-2 pl-2">Recientes</p>
                    <div className="p-2 rounded-lg hover:bg-[#282A2C] cursor-pointer text-sm text-gray-300 truncate">
                        Consulta de Stock
                    </div>
                </div>

                <div className="w-full px-4 mt-auto">
                    <button onClick={() => setIsSettingsOpen(true)} className="w-full p-2 flex items-center gap-3 text-sm text-gray-400 hover:text-white hover:bg-[#282A2C] rounded-lg transition-colors">
                        <SettingsIcon size={18} />
                        Configuración
                    </button>
                    <div className="mt-2 text-[10px] text-center text-gray-600">TaskFlow Agent v1.3 (FRESH)</div>
                </div>
            </div>

            {/* Main Chat Area */}
            <div
                className="flex-1 flex flex-col relative"
            >
                {/* OVERLAY TRAP - Only Visible when Dragging */}
                {/* This acts as a net to catch any 'Leave' event or 'Drop' event reliably */}
                {isDragging && (
                    <div
                        className="fixed inset-0 z-[100] bg-black/10 flex items-center justify-center"
                        onDragEnter={handleOverlayDragEnter}
                        onDragOver={handleOverlayDragOver}
                        onDragLeave={handleOverlayDragLeave}
                        onDrop={handleOverlayDrop}
                        onMouseUp={handleOverlayMouseUp}
                    >
                        {/* We can put the Drop Visualizer INSIDE this overlay to guarantee centering */}
                        {/* Or keep it separate. Let's keep the Overlay as a purely functional trap,
                             but hey, if it covers the screen, the visualizer should be ON TOP or INSIDE it.
                             Let's leave the visualizer where it is (Input Area) for choreography,
                             BUT we need to make sure the Overlay allows pointer events to pass through?
                             No, the Overlay MUST capture events to work as a trap.
                             So the Drop Target must be visually maintained but the Overlay catches the drop.

                             Wait, if the Overlay is z-[100], and the Drop Target is z-50, the Overlay blocks the Drop Target.
                             That's perfect. The Overlay *IS* the Drop Target effectively.
                          */}
                    </div>
                )}

                {/* PROTAGONIST SPHERE - Welcome screen and Drag */}
                {(isWelcome || isDragging) && (
                    <motion.div
                        className="fixed z-[60] pointer-events-none"
                        initial={{ opacity: 0, scale: 0.3 }}
                        animate={{
                            opacity: 1,
                            // Fullscreen for drag, centered for welcome
                            top: isDragging ? '50%' : '50%',
                            left: isDragging ? '50%' : (isSidebarOpen ? 'calc(50% + 112px)' : '50%'),
                            x: '-50%',
                            y: '-50%',
                            scale: isDragging ? 1.0 : 1.2,
                        }}
                        transition={{ type: "spring", stiffness: 120, damping: 20 }}
                    >
                        <div className={isDragging
                            ? "w-[95vw] h-[80vh] max-w-[1200px]"
                            : "w-32 h-32 sm:w-48 sm:h-48 md:w-64 md:h-64"}>
                            <BloomVisualizer
                                audioData={audioData}
                                color={soulColor}
                                status={status}
                                sizeFactor={isDragging ? 1.2 : (isWelcome ? 1.1 : 1.0)}
                                isDragging={isDragging}
                            />
                        </div>
                    </motion.div>
                )}

                {/* Header */}
                <div className="p-4 flex justify-between items-center z-20 h-16">
                    <div className="flex items-center gap-2">
                        <button onClick={() => setIsSidebarOpen(!isSidebarOpen)} className="p-2 hover:bg-[#282A2C] rounded-full text-gray-400">
                            <Menu size={20} />
                        </button>
                        <span className="text-lg font-medium text-gray-200">TaskFlow Agent</span>
                    </div>
                </div>

                {/* Messages or Welcome Screen */}
                <div className="flex-1 overflow-y-auto custom-scrollbar p-4 md:px-20 lg:px-40 flex flex-col gap-6">
                    {messages.length === 0 && (
                        <div className="h-full flex flex-col justify-center items-center gap-8">
                            <div className="w-24 h-24 md:w-32 md:h-32 pointer-events-none" /> {/* Placeholder for spacing */}
                        </div>
                    )}

                    {messages.map((msg, i) => {
                        const isLastAssistant = (msg.role === 'assistant' && i === lastAssistantIndex);

                        return (
                            <div
                                key={i}
                                ref={isLastAssistant ? lastMessageRef : null}
                                className={`flex gap-4 ${msg.role === 'user' ? 'justify-end' : 'justify-start mb-8'} animate-in fade-in slide-in-from-bottom-4 duration-700`}
                            >
                                {msg.role !== 'user' && (
                                    <div className="w-12 h-12 sm:w-16 sm:h-16 md:w-20 md:h-20 flex-shrink-0 relative flex items-center justify-center">
                                        {isLastAssistant && status !== 'processing' && (
                                            <motion.div className="w-full h-full" layoutId="protagonist-sphere">
                                                <BloomVisualizer
                                                    audioData={audioData}
                                                    color={soulColor}
                                                    status={status}
                                                    sizeFactor={1.0}
                                                    isDragging={false}
                                                />
                                            </motion.div>
                                        )}
                                    </div>
                                )}
                                <div className={`max-w-[85%] p-4 rounded-2xl leading-relaxed ${msg.role === 'user'
                                    ? 'bg-[#282A2C] text-white rounded-tr-sm'
                                    : 'text-gray-200'
                                    }`}>
                                    <div className="markdown-prose whitespace-pre-wrap">{msg.content}</div>
                                </div>
                            </div>
                        );
                    })}

                    {/* Thinking sphere for subsequent messages (not welcome) */}
                    {status === 'processing' && !isWelcome && (
                        <div className="flex gap-4 justify-start mb-8 animate-in fade-in slide-in-from-bottom-4 duration-700">
                            <div className="w-12 h-12 sm:w-16 sm:h-16 md:w-20 md:h-20 flex-shrink-0 relative flex items-center justify-center">
                                <motion.div className="w-full h-full" layoutId="protagonist-sphere">
                                    <BloomVisualizer
                                        audioData={audioData}
                                        color={soulColor}
                                        status="processing"
                                        sizeFactor={1.0}
                                        isDragging={false}
                                    />
                                </motion.div>
                            </div>
                        </div>
                    )}

                    <div ref={messagesEndRef} />
                </div>

                {/* Input Area */}
                <div className="p-4 md:px-20 lg:px-40 pb-6 w-full bg-[#131314] relative">
                    {/* Drop target removed - using unified sphere instead */}

                    {/* (Input UI preserved) */}
                    {attachedFile && (
                        <div className="mb-3 animate-in slide-in-from-bottom-2 fade-in">
                            <div className="inline-flex items-center gap-3 bg-[#1E1F20] border border-gray-700/50 rounded-xl p-2 pr-4 shadow-lg ring-1 ring-[#A8C7FA]/30">
                                <span className="text-sm text-gray-200 font-medium truncate max-w-[200px] pl-2">{attachedFile.name}</span>
                                <button onClick={() => setAttachedFile(null)}><X size={16} /></button>
                            </div>
                        </div>
                    )}
                    <div className={`relative flex items-center bg-[#1E1F20] rounded-full border border-gray-700/50 focus-within:bg-[#282A2C] focus-within:border-gray-600 transition-all shadow-md group ${attachedFile ? 'ring-2 ring-[#A8C7FA]' : ''}`}>
                        <button className="p-3 pl-4 text-gray-400 hover:text-white transition-colors">
                            <Plus size={20} className="group-hover:rotate-90 transition-transform duration-300" />
                        </button>
                        <input
                            type="text"
                            value={input}
                            onChange={(e) => setInput(e.target.value)}
                            onKeyDown={handleKeyDown}
                            placeholder={attachedFile ? "Añade una instrucción..." : "Escribe tu comando..."}
                            className="flex-1 bg-transparent border-none text-white focus:outline-none h-12 px-2 placeholder-gray-500 font-light"
                            disabled={status === 'processing'}
                        />
                        <div className="flex items-center gap-1 pr-2">
                            <button
                                onClick={handleSend}
                                className="p-2 text-[#A8C7FA] hover:text-white hover:bg-[#A8C7FA]/20 rounded-full transition-colors animate-in zoom-in"
                            >
                                <Send size={20} />
                            </button>
                        </div>
                    </div>
                </div>
            </div>

            <SettingsPanel
                isOpen={isSettingsOpen}
                onClose={() => setIsSettingsOpen(false)}
                soulColor={soulColor}
                setSoulColor={setSoulColor}
                voiceSpeed={voiceSpeed}
                setVoiceSpeed={setVoiceSpeed}
            />
            <audio ref={audioElRef} className="hidden" crossOrigin="anonymous" />
        </div>
    );
};

export default ChatLayout;
