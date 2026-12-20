import React, { useEffect, useRef, useState } from 'react';
import { Html5Qrcode } from 'html5-qrcode';
import { Camera, Upload, XCircle } from 'lucide-react';

interface QRScannerProps {
  onScan: (decodedText: string) => void;
}

export function QRScannerBox({ onScan }: QRScannerProps) {
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState('');
  const scannerRef = useRef<Html5Qrcode | null>(null);
  const elementId = 'wedwise-qr-reader';

  const stopScanner = async () => {
    if (scannerRef.current) {
      try {
        if (scannerRef.current.isScanning) {
          await scannerRef.current.stop();
        }
        await scannerRef.current.clear();
      } catch {
        // ignore cleanup error
      }
      scannerRef.current = null;
    }
    setScanning(false);
  };

  useEffect(() => {
    return () => {
      stopScanner();
    };
  }, []);

  const startCamera = async () => {
    setError('');
    try {
      await stopScanner();
      const instance = new Html5Qrcode(elementId);
      scannerRef.current = instance;
      await instance.start(
        { facingMode: 'environment' },
        { fps: 10, qrbox: { width: 230, height: 230 } },
        (decodedText) => {
          stopScanner();
          onScan(decodedText);
        },
        () => {},
      );
      setScanning(true);
    } catch (err: any) {
      setError(
        err?.message ||
          'Camera unavailable on this device. You can upload a QR image below or enter the Registration ID manually.',
      );
      setScanning(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    try {
      const temp = new Html5Qrcode('wedwise-qr-file-temp');
      const decoded = await temp.scanFile(file, true);
      onScan(decoded);
    } catch {
      setError('Could not read a valid QR code from that image. Please try another photo or use Manual Check-In.');
    }
    e.target.value = '';
  };

  return (
    <div className="space-y-4">
      <div className="overflow-hidden rounded-2xl border border-[#C5A059]/30 bg-[#231D16] p-3">
        <div
          id={elementId}
          className={`mx-auto min-h-[240px] max-w-sm overflow-hidden rounded-xl bg-[#2E251C] ${
            scanning ? '' : 'flex items-center justify-center'
          }`}
        >
          {!scanning && (
            <div className="p-6 text-center text-[#DFC68F]">
              <Camera className="mx-auto mb-3 h-10 w-10 opacity-80" />
              <p className="text-sm font-medium text-white">Live Camera QR Entrance Scanner</p>
              <p className="mt-1 text-xs text-[#D7CBB8]">
                Click below to enable webcam or upload a guest QR image
              </p>
            </div>
          )}
        </div>
        <div id="wedwise-qr-file-temp" className="hidden" />
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-[#EBC0C0] bg-[#FCEBEB] px-3.5 py-2.5 text-xs text-[#9E3535]">
          <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="flex flex-wrap gap-3">
        {!scanning ? (
          <button
            type="button"
            onClick={startCamera}
            className="champagne-btn inline-flex flex-1 items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold"
          >
            <Camera className="h-4 w-4" />
            Start Camera Scan
          </button>
        ) : (
          <button
            type="button"
            onClick={stopScanner}
            className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl border border-[#B84A4A] bg-[#FCEBEB] px-4 py-2.5 text-sm font-semibold text-[#9E3535]"
          >
            Stop Camera
          </button>
        )}

        <label className="inline-flex flex-1 cursor-pointer items-center justify-center gap-2 rounded-xl border border-[#C5A059]/45 bg-white px-4 py-2.5 text-sm font-semibold text-[#3A3127] transition hover:bg-[#FBF3E0]">
          <Upload className="h-4 w-4 text-[#A47E3A]" />
          Upload QR Image
          <input type="file" accept="image/*" onChange={handleFileUpload} className="hidden" />
        </label>
      </div>
    </div>
  );
}
