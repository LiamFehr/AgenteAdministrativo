import React from 'react';
import { Settings, X } from 'lucide-react';

const SettingsPanel = ({ isOpen, onClose, soulColor, setSoulColor, voiceSpeed, setVoiceSpeed }) => {
    if (!isOpen) return null;

    return (
        <div className="absolute top-4 right-4 z-50 bg-black/40 backdrop-blur-md border border-white/10 rounded-2xl p-6 w-80 shadow-2xl animate-in fade-in slide-in-from-top-5">
            <div className="flex justify-between items-center mb-6">
                <h2 className="text-white font-light text-lg tracking-wider">Configuración</h2>
                <button onClick={onClose} className="text-white/50 hover:text-white transition-colors">
                    <X size={20} />
                </button>
            </div>

            {/* Color Picker */}
            <div className="mb-6">
                <label className="block text-white/50 text-xs uppercase tracking-widest mb-3">Color del Alma (RGB)</label>
                <div className="grid grid-cols-5 gap-2">
                    {[
                        "120, 119, 198", // Purple (Default)
                        "56, 189, 248", // Cyan
                        "239, 68, 68",   // Red
                        "34, 197, 94",   // Green
                        "234, 179, 8"    // Yellow
                    ].map((rgb) => (
                        <button
                            key={rgb}
                            onClick={() => setSoulColor(rgb)}
                            className={`w-10 h-10 rounded-full border-2 transition-all ${soulColor === rgb ? 'border-white scale-110' : 'border-transparent hover:scale-105'}`}
                            style={{ backgroundColor: `rgb(${rgb})` }}
                        />
                    ))}
                </div>
                <div className="mt-3 flex items-center gap-2">
                    <span className="text-white/30 text-xs">Custom:</span>
                    <input
                        type="text"
                        value={soulColor}
                        onChange={(e) => setSoulColor(e.target.value)}
                        className="bg-white/5 border border-white/10 rounded px-2 py-1 text-xs text-white w-full font-mono focus:outline-none focus:border-white/30"
                        placeholder="r, g, b"
                    />
                </div>
            </div>

            {/* Voice Speed */}
            <div>
                <label className="block text-white/50 text-xs uppercase tracking-widest mb-3">Velocidad de Voz</label>
                <input
                    type="range"
                    min="0.8"
                    max="1.5"
                    step="0.1"
                    value={voiceSpeed}
                    onChange={(e) => setVoiceSpeed(parseFloat(e.target.value))}
                    className="w-full accent-white h-1 bg-white/20 rounded-lg appearance-none cursor-pointer"
                />
                <div className="flex justify-between text-white/30 text-xs mt-1">
                    <span>Lento</span>
                    <span>{voiceSpeed}x</span>
                    <span>Rápido</span>
                </div>
            </div>
        </div>
    );
};

export default SettingsPanel;
