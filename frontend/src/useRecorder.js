import { useEffect, useRef, useState } from "react";

// Records from the microphone and hands the finished clip to onDone. onProgress gets the recording so far.
export default function useRecorder(onDone, onError, onProgress) {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const recorder = useRef(null);
  const starting = useRef(false);

  useEffect(() => {
    if (!recording) return;
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [recording]);

  async function start() {
    if (starting.current) return; // a double click would open a second microphone that nothing switches off
    starting.current = true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks = [];
      const media = new MediaRecorder(stream);
      media.ondataavailable = (event) => {
        chunks.push(event.data);
        if (media.state === "recording") onProgress(new Blob(chunks, { type: media.mimeType }));
      };
      media.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
        onDone(new Blob(chunks, { type: media.mimeType }));
      };
      media.start(5000); // hand over the sound every 5 seconds
      recorder.current = media;
      setSeconds(0);
      setRecording(true);
      return true;
    } catch {
      onError("The microphone could not be used. Allow access in your browser, or choose a file.");
    } finally {
      starting.current = false;
    }
  }

  return { recording, seconds, start, stop: () => recorder.current?.stop() };
}
