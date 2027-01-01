import { useEffect, useRef, useState } from "react";

// Records from the microphone and hands the finished clip to onDone.
export default function useRecorder(onDone, onError) {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const recorder = useRef(null);

  useEffect(() => {
    if (!recording) return;
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [recording]);

  async function start() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks = [];
      const media = new MediaRecorder(stream);
      media.ondataavailable = (event) => chunks.push(event.data);
      media.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
        onDone(new Blob(chunks, { type: media.mimeType }));
      };
      media.start();
      recorder.current = media;
      setSeconds(0);
      setRecording(true);
    } catch {
      onError("The microphone could not be used. Allow access in your browser, or choose a file.");
    }
  }

  return { recording, seconds, start, stop: () => recorder.current?.stop() };
}
