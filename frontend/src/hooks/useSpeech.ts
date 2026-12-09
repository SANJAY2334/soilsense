import { useCallback, useRef, useState } from "react";
import type { Lang } from "../locales/translations";

export function useSpeech() {
  const [speaking, setSpeaking] = useState(false);
  const [voiceNote, setVoiceNote] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const stop = useCallback(() => {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    setSpeaking(false);
  }, []);

  const speak = useCallback(
    async (text: string, lang: Lang) => {
      stop();
      setVoiceNote(null);

      const voices = "speechSynthesis" in window ? window.speechSynthesis.getVoices() : [];
      const targetPrefix = lang === "kn" ? "kn" : "en";
      const matchingVoice = voices.find((v) => v.lang.toLowerCase().startsWith(targetPrefix));

      if ("speechSynthesis" in window && (lang === "en" || matchingVoice)) {
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = lang === "kn" ? "kn-IN" : "en-IN";
        if (matchingVoice) utter.voice = matchingVoice;
        utter.onend = () => setSpeaking(false);
        utter.onerror = () => setSpeaking(false);
        setSpeaking(true);
        window.speechSynthesis.speak(utter);
        return;
      }

      // Fallback to server gTTS when Kannada local voice is unavailable and online
      if (navigator.onLine) {
        try {
          setSpeaking(true);
          const res = await fetch("/api/v1/tts", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text, language: lang }),
          });
          if (!res.ok) throw new Error("TTS fallback unavailable");
          const blob = await res.blob();
          const url = URL.createObjectURL(blob);
          const audio = new Audio(url);
          audioRef.current = audio;
          audio.onended = () => {
            URL.revokeObjectURL(url);
            setSpeaking(false);
          };
          audio.onerror = () => setSpeaking(false);
          await audio.play();
          return;
        } catch {
          setSpeaking(false);
          setVoiceNote(
            lang === "kn"
              ? "ಕನ್ನಡ ಧ್ವನಿ ಪ್ಲೇಬ್ಯಾಕ್ ಲಭ್ಯವಿಲ್ಲ; ದಯವಿಟ್ಟು ಪಠ್ಯ ಸಲಹೆಯನ್ನು ಓದಿ."
              : "Voice playback unavailable; please read the text advisory."
          );
          return;
        }
      }

      setVoiceNote(
        lang === "kn"
          ? "ಆಫ್‌ಲೈನ್‌ನಲ್ಲಿ ಕನ್ನಡ ಧ್ವನಿ ಲಭ್ಯವಿಲ್ಲ (ಸಾಧನದಲ್ಲಿ ಕನ್ನಡ TTS ಧ್ವನಿ ಸ್ಥಾಪಿಸಲಾಗಿಲ್ಲ)."
          : "Offline voice unavailable for this device."
      );
    },
    [stop]
  );

  return { speaking, voiceNote, speak, stop };
}
