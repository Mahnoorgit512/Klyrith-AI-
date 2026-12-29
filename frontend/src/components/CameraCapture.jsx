
import { useEffect, useRef, useState } from "react";
import {
  Camera,
  X,
  RotateCcw,
  Trash2,
  LoaderCircle,
  Image as ImageIcon,
} from "lucide-react";

import api from "../services/api";

export default function CameraCapture() {
  const [cameraOpen, setCameraOpen] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const [processedImage, setProcessedImage] = useState("");
  const [metadata, setMetadata] = useState(null);

  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const imageUrlRef = useRef("");

  const stopCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }

    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  };

  const clearProcessedImage = () => {
    if (imageUrlRef.current) {
      URL.revokeObjectURL(imageUrlRef.current);
      imageUrlRef.current = "";
    }

    setProcessedImage("");
    setMetadata(null);
  };

  const closeCamera = () => {
    stopCamera();
    setCameraOpen(false);
    setCameraError("");
  };

  const openCamera = async () => {
    setCameraError("");

    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError(
        "Camera access requires localhost or HTTPS and a supported browser."
      );
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 1280 },
          height: { ideal: 960 },
        },
        audio: false,
      });

      streamRef.current = stream;
      setCameraOpen(true);
    } catch (error) {
      if (error.name === "NotAllowedError") {
        setCameraError(
          "Camera permission was denied. Allow camera access in your browser settings."
        );
      } else if (error.name === "NotFoundError") {
        setCameraError("No camera was found on this device.");
      } else {
        setCameraError(error.message || "Unable to open the camera.");
      }
    }
  };

  useEffect(() => {
    if (!cameraOpen || !videoRef.current || !streamRef.current) return;

    const video = videoRef.current;
    video.srcObject = streamRef.current;

    video.play().catch(() => {
      setCameraError("Unable to start the camera preview.");
    });
  }, [cameraOpen]);

  useEffect(() => {
    return () => {
      stopCamera();

      if (imageUrlRef.current) {
        URL.revokeObjectURL(imageUrlRef.current);
      }
    };
  }, []);

  const captureImage = async () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;

    if (!video || !canvas || !video.videoWidth || !video.videoHeight) {
      setCameraError("The camera is not ready. Please try again.");
      return;
    }

    setCameraError("");
    setProcessing(true);

    try {
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;

      const context = canvas.getContext("2d");

      if (!context) {
        throw new Error("Unable to prepare the captured image.");
      }

      context.drawImage(video, 0, 0, canvas.width, canvas.height);

      const blob = await new Promise((resolve, reject) => {
        canvas.toBlob(
          (result) => {
            if (result) resolve(result);
            else reject(new Error("Unable to capture the image."));
          },
          "image/jpeg",
          0.92
        );
      });

      if (blob.size > 10 * 1024 * 1024) {
        throw new Error("The captured image exceeds the 10 MB limit.");
      }

      const form = new FormData();
      form.append(
        "file",
        new File([blob], "klyrith-camera.jpg", {
          type: "image/jpeg",
        })
      );

      const response = await api.post("/images/process", form, {
        responseType: "blob",
      });

      if (!response.data || response.data.size === 0) {
        throw new Error("The image processing service returned an empty image.");
      }

      const contentType = response.headers?.["content-type"] || "";

      if (contentType.includes("application/json")) {
        const errorText = await response.data.text();
        let message = "Image processing failed.";

        try {
          const parsed = JSON.parse(errorText);
          message = parsed.detail || message;
        } catch {
          // Keep the fallback message.
        }

        throw new Error(message);
      }

      clearProcessedImage();

      const imageUrl = URL.createObjectURL(response.data);
      imageUrlRef.current = imageUrl;

      setProcessedImage(imageUrl);
      setMetadata({
        width: response.headers?.["x-image-width"] || "",
        height: response.headers?.["x-image-height"] || "",
        size: response.data.size,
      });

      closeCamera();
    } catch (error) {
      let message =
        error.response?.data?.detail ||
        error.message ||
        "Unable to process the captured image.";

      if (error.response?.data instanceof Blob) {
        try {
          const text = await error.response.data.text();
          const parsed = JSON.parse(text);
          message = parsed.detail || message;
        } catch {
          // Keep the original error message.
        }
      }

      setCameraError(message);
    } finally {
      setProcessing(false);
    }
  };

  const retakeImage = async () => {
    clearProcessedImage();
    await openCamera();
  };

  const removeImage = () => {
    clearProcessedImage();
    setCameraError("");
  };

  const overlayStyle = {
    position: "fixed",
    inset: 0,
    zIndex: 10000,
    background: "rgba(10, 8, 7, 0.92)",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    padding: "20px",
  };

  const panelStyle = {
    width: "100%",
    maxWidth: "650px",
    maxHeight: "90vh",
    overflowY: "auto",
    background: "#1c1713",
    border: "1px solid rgba(219, 177, 137, 0.2)",
    borderRadius: "16px",
    padding: "20px",
    color: "#eee2d4",
  };

  const actionStyle = {
    border: "1px solid rgba(219, 177, 137, 0.25)",
    borderRadius: "9px",
    padding: "10px 15px",
    background: "#2b2119",
    color: "#eee2d4",
    cursor: "pointer",
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "8px",
    fontSize: "13px",
  };

  return (
    <>
      <button
        type="button"
        className="voice-button"
        onClick={openCamera}
        disabled={processing}
        title="Capture an image"
        aria-label="Open camera"
      >
        <Camera size={18} />
      </button>

      {cameraError && !cameraOpen && (
        <p className="notice error" role="alert">
          {cameraError}
        </p>
      )}

      {cameraOpen && (
        <div style={overlayStyle}>
          <div style={panelStyle}>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                marginBottom: "16px",
              }}
            >
              <div>
                <strong>Capture an image</strong>
                <p style={{ fontSize: "12px", opacity: 0.65, marginTop: "5px" }}>
                  Capture a still image for OpenCV processing.
                </p>
              </div>

              <button
                type="button"
                style={actionStyle}
                onClick={closeCamera}
                disabled={processing}
                aria-label="Close camera"
              >
                <X size={17} />
              </button>
            </div>

            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              style={{
                display: "block",
                width: "100%",
                maxHeight: "55vh",
                background: "#090807",
                borderRadius: "12px",
                objectFit: "contain",
              }}
            />

            <canvas ref={canvasRef} hidden />

            {cameraError && (
              <p className="notice error" role="alert">
                {cameraError}
              </p>
            )}

            <div
              style={{
                display: "flex",
                gap: "10px",
                justifyContent: "flex-end",
                marginTop: "16px",
              }}
            >
              <button
                type="button"
                style={actionStyle}
                onClick={closeCamera}
                disabled={processing}
              >
                Cancel
              </button>

              <button
                type="button"
                style={{
                  ...actionStyle,
                  background: "#9b704b",
                  borderColor: "#9b704b",
                }}
                onClick={captureImage}
                disabled={processing}
              >
                {processing ? (
                  <>
                    <LoaderCircle size={16} />
                    Processing...
                  </>
                ) : (
                  <>
                    <Camera size={16} />
                    Capture image
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {processedImage && (
        <div
          style={{
            marginTop: "12px",
            padding: "12px",
            background: "rgba(219, 177, 137, 0.06)",
            border: "1px solid rgba(219, 177, 137, 0.16)",
            borderRadius: "12px",
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "8px",
              marginBottom: "10px",
              fontSize: "13px",
            }}
          >
            <ImageIcon size={16} />
            <strong>OpenCV processed image</strong>
          </div>

          <img
            src={processedImage}
            alt="Image processed by Klyrith"
            style={{
              display: "block",
              width: "100%",
              maxHeight: "280px",
              objectFit: "contain",
              borderRadius: "8px",
              background: "#090807",
            }}
          />

          <p style={{ fontSize: "12px", opacity: 0.7, marginTop: "9px" }}>
            {metadata?.width && metadata?.height
              ? `${metadata.width} × ${metadata.height} · `
              : ""}
            {(metadata?.size / 1024).toFixed(1)} KB
          </p>

          <div style={{ display: "flex", gap: "8px", marginTop: "10px" }}>
            <button
              type="button"
              style={actionStyle}
              onClick={retakeImage}
            >
              <RotateCcw size={15} />
              Retake
            </button>

            <button
              type="button"
              style={actionStyle}
              onClick={removeImage}
            >
              <Trash2 size={15} />
              Remove
            </button>
          </div>

          <p style={{ fontSize: "11px", opacity: 0.6, marginTop: "10px" }}>
            This image is only processed and previewed. It has not been sent
            to the chat model.
          </p>
        </div>
      )}
    </>
  );
}
