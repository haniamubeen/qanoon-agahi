import React, { useState, useCallback, useRef, useEffect } from 'react';
import { FileText, Scale, MapPin, ListChecks, Bot, Volume2, VolumeX, ChevronDown, Settings2, Loader2 } from 'lucide-react';
import { apiTTSCancel, apiTTSPrepare, apiTTSSpeak, apiTTSVoices } from '../api';

function Section({ icon: Icon, iconColor, title, children, isRTL }) {
  return (
    <div className={`bg-brand-50 dark:bg-dark-card border border-slate-200 dark:border-dark-border rounded-2xl p-5 flex flex-col gap-4 shadow-sm ${isRTL ? 'text-right' : ''}`} dir={isRTL ? 'rtl' : 'ltr'}>
      <h3 className="font-bold flex items-center gap-2 text-slate-800 dark:text-slate-100 text-[0.95rem] uppercase tracking-wide">
        <Icon size={17} className={iconColor} />
        {title}
      </h3>
      {children}
    </div>
  );
}


// ── TTS Hook (100% Offline Kokoro + Orpheus-Urdu, chunked prefetch playback) ──
function useSpeech() {
  const [isPlaying, setIsPlaying] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [progress, setProgress] = useState('');
  const audioRef = useRef(null);
  const blobUrlRef = useRef(null);
  const abortRef = useRef(null);
  const sessionIdRef = useRef(0);

  const [voices, setVoices] = useState([]);
  const [selectedVoice, setSelectedVoice] = useState(() => {
    return localStorage.getItem('qa_tts_voice') || '';
  });
  const [rate, setRate] = useState(() => {
    return localStorage.getItem('qa_tts_rate') || '+0%';
  });

  // Load available voices from backend & clear stale saved voice IDs
  useEffect(() => {
    apiTTSVoices()
      .then(data => {
        const list = data.voices || [];
        setVoices(list);
        const saved = localStorage.getItem('qa_tts_voice') || '';
        if (saved && saved !== 'browser_native' && !list.some(v => v.name === saved)) {
          localStorage.removeItem('qa_tts_voice');
          setSelectedVoice('');
        }
      })
      .catch(() => {}); // Silently fail if backend not available
  }, []);

  // Keep selectedVoice and rate synchronized across all rendered message cards
  useEffect(() => {
    const onSettingsSync = () => {
      setSelectedVoice(localStorage.getItem('qa_tts_voice') || '');
      setRate(localStorage.getItem('qa_tts_rate') || '+0%');
    };
    window.addEventListener('qa-tts-settings-changed', onSettingsSync);
    window.addEventListener('storage', onSettingsSync);
    return () => {
      window.removeEventListener('qa-tts-settings-changed', onSettingsSync);
      window.removeEventListener('storage', onSettingsSync);
    };
  }, []);

  // Stop all playback and cancel in-flight fetches + backend GPU job immediately
  const stop = useCallback((notifyServer = false) => {
    sessionIdRef.current += 1;
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
      if (notifyServer) {
        apiTTSCancel();
      }
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (blobUrlRef.current) {
      URL.revokeObjectURL(blobUrlRef.current);
      blobUrlRef.current = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    setIsPlaying(false);
    setIsLoading(false);
    setProgress('');
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stop();
    };
  }, [stop]);

  const selectVoice = useCallback((voiceName) => {
    setSelectedVoice(voiceName);
    if (voiceName) {
      localStorage.setItem('qa_tts_voice', voiceName);
    } else {
      localStorage.removeItem('qa_tts_voice');
    }
    window.dispatchEvent(new Event('qa-tts-settings-changed'));
  }, []);

  const changeRate = useCallback((newRate) => {
    setRate(newRate);
    localStorage.setItem('qa_tts_rate', newRate);
    window.dispatchEvent(new Event('qa-tts-settings-changed'));
  }, []);

  // Offline / Air-Gapped SpeechSynthesis fallback
  const speakNative = useCallback((text, language, rateStr) => {
    return new Promise((resolve, reject) => {
      if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
        reject(new Error('Browser does not support Speech Synthesis'));
        return;
      }

      window.speechSynthesis.cancel();

      // Convert rate string like "+0%", "+15%", "-15%" to multiplier 0.6 - 1.8
      let numRate = 1.0;
      try {
        const val = parseInt(rateStr.replace('%', '').replace('+', ''), 10);
        if (!isNaN(val)) {
          numRate = Math.max(0.6, Math.min(1.8, 1.0 + (val / 100)));
        }
      } catch {
        numRate = 1.0;
      }

      const utterance = new SpeechSynthesisUtterance(text);
      utterance.rate = numRate;

      if (language === 'urdu_script' || language === 'roman_urdu') {
        utterance.lang = 'ur-PK';
      } else {
        utterance.lang = 'en-US';
      }

      // Match system voice if available
      const avail = window.speechSynthesis.getVoices();
      if (avail && avail.length > 0) {
        let match = null;
        if (language === 'urdu_script' || language === 'roman_urdu') {
          match = avail.find(v => v.lang.startsWith('ur') || v.lang.startsWith('hi')) ||
                  avail.find(v => v.name.toLowerCase().includes('urdu') || v.name.toLowerCase().includes('hindi'));
        }
        if (!match) {
          match = avail.find(v => v.lang.startsWith('en')) || avail[0];
        }
        if (match) utterance.voice = match;
      }

      utterance.onstart = () => {
        setIsPlaying(true);
        setIsLoading(false);
      };

      utterance.onend = () => {
        setIsPlaying(false);
        setIsLoading(false);
      };

      utterance.onerror = (err) => {
        setIsPlaying(false);
        setIsLoading(false);
        if (err.error === 'interrupted' || err.error === 'canceled') {
          resolve({ fallback: true });
        } else {
          reject(err);
        }
      };

      window.speechSynthesis.speak(utterance);
      setIsPlaying(true);
      setIsLoading(false);
      resolve({ fallback: true });
    });
  }, []);

  const speak = useCallback(async (text, language) => {
    stop();
    const mySession = sessionIdRef.current;
    const controller = new AbortController();
    abortRef.current = controller;
    setIsLoading(true);
    setProgress('Preparing…');

    // Always read the latest persisted selection in case another card changed it
    const activeVoice = localStorage.getItem('qa_tts_voice') || '';
    const activeRate = localStorage.getItem('qa_tts_rate') || '+0%';

    // If user explicitly chose device voice
    if (activeVoice === 'browser_native') {
      return await speakNative(text, language, activeRate);
    }

    const playBlob = (blob) => new Promise((resolve, reject) => {
      if (blobUrlRef.current) {
        URL.revokeObjectURL(blobUrlRef.current);
      }
      const url = URL.createObjectURL(blob);
      blobUrlRef.current = url;
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => resolve();
      audio.onerror = (e) => reject(e);
      audio.play().catch(reject);
    });

    // Helper: enforce a per-request timeout so Listen never stays stuck spinning forever
    const withTimeout = async (fn, ms) => {
      const reqCtrl = new AbortController();
      const onParentAbort = () => reqCtrl.abort();
      controller.signal.addEventListener('abort', onParentAbort);
      const timer = setTimeout(() => reqCtrl.abort(), ms);
      try {
        return await fn(reqCtrl.signal);
      } catch (err) {
        if (reqCtrl.signal.aborted && !controller.signal.aborted) {
          throw new Error(`TTS request timed out after ${Math.round(ms / 1000)}s. Please try again.`);
        }
        throw err;
      } finally {
        clearTimeout(timer);
        controller.signal.removeEventListener('abort', onParentAbort);
      }
    };

    // Offline-first chunked synthesis: prepare once (single transliteration), play chunk 1 ASAP, prefetch next
    try {
      const prepared = await withTimeout(
        (sig) => apiTTSPrepare(text, language, activeVoice || null, sig),
        60000
      );
      if (sessionIdRef.current !== mySession) return { fallback: false };

      const chunks = (prepared.chunks && prepared.chunks.length > 0) ? prepared.chunks : [text];
      const targetVoice = prepared.voice || activeVoice || null;
      const targetLang = prepared.language || language;
      const chunkTimeoutMs = (targetVoice && targetVoice.startsWith('indic-ur-')) ? 120000 : 45000;

      const fetchChunk = (idx) =>
        withTimeout(
          (sig) => apiTTSSpeak(chunks[idx], targetLang, targetVoice, activeRate, {
            skipTranslit: true,
            signal: sig,
          }),
          chunkTimeoutMs
        );

      let nextPromise = fetchChunk(0);

      for (let i = 0; i < chunks.length; i++) {
        if (sessionIdRef.current !== mySession) return { fallback: false };

        setProgress(`${i + 1}/${chunks.length}`);
        if (i === 0) setIsLoading(true);

        const blob = await nextPromise;
        if (sessionIdRef.current !== mySession) return { fallback: false };
        if (!blob || blob.size === 0) throw new Error('Received empty audio from backend');

        // Start generating chunk i+1 while chunk i plays
        if (i + 1 < chunks.length) {
          nextPromise = fetchChunk(i + 1);
        }

        setIsLoading(false);
        setIsPlaying(true);
        await playBlob(blob);
      }

      if (sessionIdRef.current === mySession) {
        stop();
      }
      return { fallback: false };
    } catch (neuralErr) {
      if (neuralErr && neuralErr.name === 'AbortError' && controller.signal.aborted) {
        return { fallback: false };
      }
      if (sessionIdRef.current !== mySession) {
        return { fallback: false };
      }
      // Do NOT silently hijack an explicit voice selection or Urdu/Roman Urdu with Windows English voice!
      const isUrduOrRoman = language === 'urdu_script' || language === 'roman_urdu';
      if (activeVoice || isUrduOrRoman) {
        console.error('[TTS] Selected/Urdu voice failed:', neuralErr);
        stop();
        throw neuralErr;
      }
      console.warn('[TTS] Auto English TTS failed, activating browser-native fallback:', neuralErr);
      try {
        const res = await speakNative(text, language, activeRate);
        return res;
      } catch (nativeErr) {
        console.error('[TTS] Native fallback also failed:', nativeErr);
        stop();
        throw nativeErr;
      }
    }
  }, [selectedVoice, rate, speakNative, stop]);

  return { isPlaying, isLoading, progress, speak, stop, voices, selectedVoice, selectVoice, rate, changeRate };
}


// ── Voice Settings Panel ────────────────────────────────────────────────────
function VoiceSettings({ voices, selectedVoice, onSelectVoice, rate, onChangeRate, onClose }) {
  // Group voices by language
  const groupedVoices = {};
  voices.forEach(v => {
    const langKey = v.language.split('-')[0];
    const langLabel =
      langKey === 'en' ? '🇬🇧 English' :
      langKey === 'ur' ? '🇵🇰 Urdu' :
      langKey === 'hi' ? '🇮🇳 Hindi' :
      langKey === 'ar' ? '🇸🇦 Arabic' :
      v.language;
    if (!groupedVoices[langLabel]) groupedVoices[langLabel] = [];
    groupedVoices[langLabel].push(v);
  });

  // Priority order: Urdu first, Hindi second, English third
  const priorityOrder = ['🇵🇰 Urdu', '🇮🇳 Hindi', '🇬🇧 English'];
  const sortedKeys = Object.keys(groupedVoices).sort((a, b) => {
    const ai = priorityOrder.indexOf(a);
    const bi = priorityOrder.indexOf(b);
    if (ai !== -1 && bi !== -1) return ai - bi;
    if (ai !== -1) return -1;
    if (bi !== -1) return 1;
    return a.localeCompare(b);
  });

  // Convert rate string to slider value
  const ratePercent = parseInt(rate.replace('%', '').replace('+', ''), 10);
  const rateValues = [
    { label: 'Very Slow', value: '-30%' },
    { label: 'Slow', value: '-15%' },
    { label: 'Normal', value: '+0%' },
    { label: 'Fast', value: '+15%' },
    { label: 'Very Fast', value: '+30%' },
  ];

  return (
    <div className="absolute right-0 top-full mt-2 z-50 w-80 bg-white dark:bg-dark-surface border border-slate-200 dark:border-dark-border rounded-2xl shadow-xl overflow-hidden animate-fade-in">
      {/* Header */}
      <div className="px-4 py-3 border-b border-slate-100 dark:border-dark-border bg-slate-50 dark:bg-dark-card">
        <h4 className="text-sm font-bold text-slate-700 dark:text-slate-200 flex items-center gap-2">
          <Settings2 size={14} />
          Voice Settings
        </h4>
        <p className="text-[10px] text-slate-400 dark:text-dark-muted mt-0.5">
          100% Offline Local TTS · Kokoro (EN) + Indic-Parler (UR)
        </p>
      </div>

      {/* Speed control */}
      <div className="px-4 py-3 border-b border-slate-100 dark:border-dark-border">
        <label className="text-[11px] font-bold text-slate-500 dark:text-dark-muted uppercase tracking-wider block mb-2">
          Speed
        </label>
        <div className="flex flex-wrap gap-1.5">
          {rateValues.map(rv => (
            <button
              key={rv.value}
              onClick={() => onChangeRate(rv.value)}
              className={`px-2.5 py-1 rounded-lg text-[10px] font-semibold transition-all ${
                rate === rv.value
                  ? 'bg-accent-100 dark:bg-accent-900/40 text-accent-700 dark:text-accent-300 ring-1 ring-accent-300 dark:ring-accent-700'
                  : 'bg-slate-100 dark:bg-dark-card text-slate-500 dark:text-dark-muted hover:bg-slate-200 dark:hover:bg-dark-border'
              }`}
            >
              {rv.label}
            </button>
          ))}
        </div>
      </div>

      {/* Voice list */}
      <div className="max-h-52 overflow-y-auto">
        {/* Auto option */}
        <button
          onClick={() => { onSelectVoice(''); onClose(); }}
          className={`w-full text-left px-4 py-2.5 text-sm transition-colors flex items-center gap-2 ${
            !selectedVoice
              ? 'bg-accent-50 dark:bg-accent-900/20 text-accent-700 dark:text-accent-300 font-semibold'
              : 'text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-dark-card'
          }`}
        >
          <span className="text-base">✨</span>
          <span>Auto (Neural with Offline Fallback)</span>
        </button>

        {/* Offline Browser Native option */}
        <button
          onClick={() => { onSelectVoice('browser_native'); onClose(); }}
          className={`w-full text-left px-4 py-2.5 text-sm transition-colors flex items-center gap-2 border-b border-slate-100 dark:border-dark-border ${
            selectedVoice === 'browser_native'
              ? 'bg-accent-50 dark:bg-accent-900/20 text-accent-700 dark:text-accent-300 font-semibold'
              : 'text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-dark-card'
          }`}
        >
          <span className="text-base">💻</span>
          <div>
            <div className="font-medium text-xs">Device Voice</div>
            <div className="text-[10px] text-slate-400 dark:text-dark-muted">Browser Native · 100% Offline</div>
          </div>
        </button>

        {sortedKeys.map(langLabel => (
          <div key={langLabel}>
            <p className="px-4 pt-3 pb-1 text-[10px] font-bold text-slate-400 dark:text-dark-muted uppercase tracking-widest bg-slate-50/50 dark:bg-dark-bg/50">
              {langLabel}
            </p>
            {groupedVoices[langLabel].map(voice => (
              <button
                key={voice.name}
                onClick={() => { onSelectVoice(voice.name); onClose(); }}
                className={`w-full text-left px-4 py-2 text-sm transition-colors ${
                  selectedVoice === voice.name
                    ? 'bg-accent-50 dark:bg-accent-900/20 text-accent-700 dark:text-accent-300 font-semibold'
                    : 'text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-dark-card'
                }`}
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="truncate">{voice.display_name || voice.name}</span>
                  <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold flex-shrink-0 ${
                    voice.offline === false
                      ? 'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300'
                      : 'bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300'
                  }`}>
                    {voice.offline === false ? 'Online' : 'Offline'}
                  </span>
                </span>
                <span className="text-[10px] text-slate-400 dark:text-dark-muted">
                  {voice.language} · {voice.gender}
                </span>
              </button>
            ))}
          </div>
        ))}

        {voices.length === 0 && (
          <p className="px-4 py-4 text-xs text-slate-400 dark:text-dark-muted text-center">
            Loading voices from server...
          </p>
        )}
      </div>
    </div>
  );
}


export default function StructuredResponse({ data }) {
  if (!data) return null;

  const summary = data.summary || 'No summary provided by the AI.';
  const documents = data.docs || [];
  const lawyerType = data.lawyer || 'General Lawyer';
  const court = data.court || 'District Court';
  const steps = data.steps || [];
  const language = data.language || 'english';

  const isRTL = language === 'urdu_script';
  const isRomanUrdu = language === 'roman_urdu';

  const isRejection = documents.length === 0 && (lawyerType === 'N/A' || lawyerType === 'None');
  const hasDocs = documents.length > 0 && documents[0] !== '';
  const showLawyer = lawyerType && lawyerType !== 'N/A' && lawyerType !== 'None';
  const showCourt = court && court !== 'N/A' && court !== 'None';

  // TTS
  const { isPlaying, isLoading, progress, speak, stop, voices, selectedVoice, selectVoice, rate, changeRate } = useSpeech();
  const [showVoiceSettings, setShowVoiceSettings] = useState(false);
  const settingsRef = useRef(null);

  // Close settings when clicking outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (settingsRef.current && !settingsRef.current.contains(e.target)) {
        setShowVoiceSettings(false);
      }
    };
    if (showVoiceSettings) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => document.removeEventListener('mousedown', handleClickOutside);
    }
  }, [showVoiceSettings]);

  const [ttsError, setTtsError] = useState(null);
  const [ttsNotice, setTtsNotice] = useState(null);

  const handleListen = async () => {
    if (isPlaying || isLoading) {
      stop(true);
      return;
    }

    setTtsError(null);
    setTtsNotice(null);

    // Build full readable text using language-appropriate labels
    let fullText = summary;
    if (isRTL) {
      if (showLawyer) fullText += `۔ تجویز کردہ وکیل: ${lawyerType}۔`;
      if (showCourt) fullText += ` متعلقہ عدالت: ${court}۔`;
      if (steps.length > 0) {
        fullText += ' اگلے اقدامات: ';
        steps.forEach((step, i) => {
          fullText += `مرحلہ ${i + 1}: ${step}۔ `;
        });
      }
    } else if (isRomanUrdu) {
      if (showLawyer) fullText += `. Tajweez karda waqeel: ${lawyerType}.`;
      if (showCourt) fullText += ` Mutaliqa adalat: ${court}.`;
      if (steps.length > 0) {
        fullText += ' Aglay iqdamat: ';
        steps.forEach((step, i) => {
          fullText += `Marhala ${i + 1}: ${step}. `;
        });
      }
    } else {
      if (showLawyer) fullText += `. Recommended lawyer type: ${lawyerType}.`;
      if (showCourt) fullText += ` Appropriate court: ${court}.`;
      if (steps.length > 0) {
        fullText += ' Next steps: ';
        steps.forEach((step, i) => {
          fullText += `Step ${i + 1}: ${step}. `;
        });
      }
    }

    try {
      const res = await speak(fullText, language);
      if (res && res.fallback) {
        setTtsNotice('Audio playing via device speech (offline fallback)');
        setTimeout(() => setTtsNotice(null), 5000);
      }
    } catch (err) {
      console.error('[TTS] Audio playback error:', err);
      const msg = (err && err.message) ? err.message : 'Could not play audio. Please try again.';
      setTtsError(msg);
      setTimeout(() => setTtsError(null), 8000);
    }
  };

  // Get current voice label for display
  const currentVoiceLabel = selectedVoice === 'browser_native'
    ? 'Device'
    : selectedVoice
      ? (selectedVoice.split('-').pop() || selectedVoice).replace('Neural', '')
      : 'Auto';

  return (
    <div className="animate-slide-up w-full flex flex-col gap-4">

      {/* AI badge + Listen button + Voice settings */}
      <div className="flex items-center gap-2 text-xs text-slate-400 dark:text-dark-muted font-medium">
        <div className="w-7 h-7 rounded-full bg-accent-100 dark:bg-accent-900/50 flex items-center justify-center flex-shrink-0">
          <Bot size={14} className="text-accent-700 dark:text-accent-400" />
        </div>
        <span>AI Legal · based on Pakistani law corpus</span>

        {/* Language badge */}
        {isRomanUrdu && (
          <span className="px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-400 text-[10px] font-bold uppercase tracking-wider">
            Roman Urdu
          </span>
        )}
        {isRTL && (
          <span className="px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400 text-[10px] font-bold uppercase tracking-wider">
            اردو
          </span>
        )}

        {/* TTS Controls */}
        <div className="ml-auto flex items-center gap-1.5 relative" ref={settingsRef}>
          {/* Listen / Stop button */}
          <button
            onClick={handleListen}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11px] font-semibold transition-all duration-200
              ${isPlaying
                ? 'bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 hover:bg-red-200 dark:hover:bg-red-900/50 ring-1 ring-red-200 dark:ring-red-800/50'
                : isLoading
                  ? 'bg-amber-100 dark:bg-amber-900/30 text-amber-600 dark:text-amber-400 ring-1 ring-amber-200 dark:ring-amber-800/50 hover:bg-amber-200'
                  : 'bg-accent-50 dark:bg-accent-900/20 text-accent-700 dark:text-accent-400 hover:bg-accent-100 dark:hover:bg-accent-900/40 ring-1 ring-accent-200 dark:ring-accent-800/50'
              }
              hover:shadow-sm active:scale-95`}
            title={isPlaying ? 'Stop' : isLoading ? 'Cancel audio generation' : 'Listen to response'}
          >
            {isPlaying ? (
              <>
                <VolumeX size={13} />
                <span>Stop {progress ? `(${progress})` : ''}</span>
              </>
            ) : isLoading ? (
              <>
                <Loader2 size={13} className="animate-spin" />
                <span>Cancel {progress ? `(${progress})` : '…'}</span>
              </>
            ) : (
              <>
                <Volume2 size={13} />
                <span>Listen</span>
              </>
            )}
          </button>

          {/* Voice Settings toggle */}
          <button
            onClick={() => setShowVoiceSettings(!showVoiceSettings)}
            className={`flex items-center gap-1 px-2 py-1.5 rounded-full text-[10px] font-medium transition-all duration-200
              ${showVoiceSettings
                ? 'bg-accent-100 dark:bg-accent-900/40 text-accent-700 dark:text-accent-300 ring-1 ring-accent-300 dark:ring-accent-700'
                : 'bg-slate-100 dark:bg-dark-card text-slate-500 dark:text-dark-muted hover:bg-slate-200 dark:hover:bg-dark-border ring-1 ring-slate-200 dark:ring-dark-border'
              }
              hover:shadow-sm active:scale-95`}
            title="Voice settings"
          >
            <Settings2 size={11} />
            <span className="hidden sm:inline max-w-[60px] truncate">{currentVoiceLabel}</span>
            <ChevronDown size={10} className={`transition-transform ${showVoiceSettings ? 'rotate-180' : ''}`} />
          </button>

          {/* Voice Settings Panel */}
          {showVoiceSettings && (
            <VoiceSettings
              voices={voices}
              selectedVoice={selectedVoice}
              onSelectVoice={selectVoice}
              rate={rate}
              onChangeRate={changeRate}
              onClose={() => setShowVoiceSettings(false)}
            />
          )}
        </div>
      </div>

      {/* TTS Status Banner (Notice / Error) */}
      {(ttsNotice || ttsError) && (
        <div className={`px-4 py-2.5 rounded-xl text-xs flex items-center justify-between gap-2 shadow-sm animate-slide-up ${
          ttsError
            ? 'bg-red-50 dark:bg-red-950/40 text-red-600 dark:text-red-400 border border-red-200 dark:border-red-800/50'
            : 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800/50'
        }`}>
          <div className="flex items-center gap-2">
            <span className="text-sm">{ttsError ? '🔇' : '🔊'}</span>
            <span className="font-medium">{ttsError || ttsNotice}</span>
          </div>
          <button
            onClick={() => { setTtsError(null); setTtsNotice(null); }}
            className="text-[11px] opacity-60 hover:opacity-100 font-bold px-1"
          >
            ✕
          </button>
        </div>
      )}

      {/* Summary card */}
      <div className={`bg-brand-50 dark:bg-dark-card border border-slate-200 dark:border-dark-border rounded-2xl p-5 shadow-sm ${isRTL ? 'text-right' : ''}`} dir={isRTL ? 'rtl' : 'ltr'}>
        <p className={`text-slate-700 dark:text-slate-300 leading-relaxed text-[0.95rem] ${isRTL ? 'font-[Noto_Naskh_Arabic,serif]' : ''}`}>
          {summary}
        </p>
      </div>

      {/* Only show documents + lawyer/court grid for valid legal queries */}
      {!isRejection && (hasDocs || showLawyer || showCourt) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">

          {/* Documents */}
          {hasDocs && (
            <Section icon={FileText} iconColor="text-amber-500" title="Relevant Documents" isRTL={false}>
              <ul className="space-y-2">
                {documents.map((doc, i) => (
                  <li key={i} className="flex items-start gap-2.5 text-slate-700 dark:text-slate-300 text-sm leading-snug">
                    <div className="w-5 h-5 rounded-full bg-amber-100 dark:bg-amber-900/40 flex items-center justify-center flex-shrink-0 mt-0.5">
                      <span className="text-amber-600 dark:text-amber-400 text-[10px] font-bold">{i + 1}</span>
                    </div>
                    {doc}
                  </li>
                ))}
              </ul>
            </Section>
          )}

          {/* Lawyer + Court stacked */}
          {(showLawyer || showCourt) && (
            <div className="flex flex-col gap-4">
              {showLawyer && (
                <div className={`flex-1 bg-accent-50 dark:bg-accent-950/50 border border-accent-100 dark:border-accent-800/50 rounded-2xl p-4 flex items-center justify-between gap-3 ${isRTL ? 'flex-row-reverse' : ''}`}>
                  <div className={isRTL ? 'text-right' : ''}>
                    <span className="block text-[0.65rem] uppercase font-bold tracking-widest text-accent-600 dark:text-accent-400 mb-1">
                      Type of Lawyer
                    </span>
                    <span className={`font-semibold text-slate-800 dark:text-slate-100 text-base leading-tight ${isRTL ? 'font-[Noto_Naskh_Arabic,serif]' : ''}`}>
                      {lawyerType}
                    </span>
                  </div>
                  <div className="bg-accent-100 dark:bg-accent-900/60 p-3 rounded-xl flex-shrink-0">
                    <Scale size={22} className="text-accent-700 dark:text-accent-400" />
                  </div>
                </div>
              )}
              {showCourt && (
                <div className={`flex-1 bg-amber-50 dark:bg-amber-950/30 border border-amber-100 dark:border-amber-800/40 rounded-2xl p-4 flex items-center justify-between gap-3 ${isRTL ? 'flex-row-reverse' : ''}`}>
                  <div className={isRTL ? 'text-right' : ''}>
                    <span className="block text-[0.65rem] uppercase font-bold tracking-widest text-amber-700 dark:text-amber-400 mb-1">
                      Appropriate Court
                    </span>
                    <span className={`font-semibold text-slate-800 dark:text-slate-100 text-base leading-tight ${isRTL ? 'font-[Noto_Naskh_Arabic,serif]' : ''}`}>
                      {court}
                    </span>
                  </div>
                  <div className="bg-amber-100 dark:bg-amber-900/40 p-3 rounded-xl flex-shrink-0">
                    <MapPin size={22} className="text-amber-700 dark:text-amber-400" />
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Next Steps */}
      {steps.length > 0 && (
        <Section icon={ListChecks} iconColor="text-accent-600 dark:text-accent-400" title={isRejection ? "Suggestions" : "Next Steps"} isRTL={isRTL}>
        <ol className={`relative flex flex-col gap-0 ${isRTL ? 'pr-0 pl-0' : ''}`}>
          {steps.map((step, i) => (
            <li key={i} className={`flex gap-4 relative pb-5 last:pb-0 ${isRTL ? 'flex-row-reverse' : ''}`}>
              {i < steps.length - 1 && (
                <div className={`absolute ${isRTL ? 'right-[13px]' : 'left-[13px]'} top-7 bottom-0 w-px bg-accent-100 dark:bg-accent-800`} />
              )}
              <div className="w-7 h-7 rounded-full bg-accent-100 dark:bg-accent-900/60 text-accent-800 dark:text-accent-300 font-bold flex items-center justify-center flex-shrink-0 text-xs z-10">
                {i + 1}
              </div>
              <div className="pt-0.5">
                <p className="font-semibold text-slate-800 dark:text-slate-100 text-[0.9rem] leading-tight mb-0.5">
                  Step {i + 1}
                </p>
                <p className={`text-slate-500 dark:text-dark-muted text-sm leading-relaxed ${isRTL ? 'font-[Noto_Naskh_Arabic,serif]' : ''}`}>
                  {step}
                </p>
              </div>
            </li>
          ))}
        </ol>
      </Section>
      )}

      {/* Disclaimer footer */}
      <p className="text-xs text-slate-400 dark:text-dark-muted text-center px-4 leading-relaxed">
        ⚠️ This is an educational summary based on publicly available Pakistani law. It is not legal advice.
        <br />Always consult a qualified lawyer for your specific situation.
      </p>
    </div>
  );
}
