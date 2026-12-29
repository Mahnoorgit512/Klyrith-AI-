
import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity, ArrowDown, ArrowUp, BookOpen, BrainCircuit, ChevronLeft,
  ChevronRight, FileText, Globe2, Menu, MessageSquare, MoreHorizontal,
  Paperclip, Plus, Settings2, Sparkles, Trash2, X, PanelRight,
  Copy, Check, Command, LogOut, Mail, Lock, Eye, EyeOff,
  Mic, Square, LoaderCircle, Camera, RotateCcw
} from "lucide-react";

import api, {
  getAuthToken,
  setAuthToken,
  clearAuthSession,
  AUTH_USER_KEY
} from "./services/api";

import "./App.css";
import ResponseRenderer from "./components/ResponseRenderer";

const navGroups = [
  {
    title: "WORKSPACE",
    items: [
      { label: "New conversation", icon: Plus },
      { label: "Conversations", icon: MessageSquare },
      { label: "Knowledge vault", icon: BookOpen },
    ],
  },
  {
    title: "INTELLIGENCE",
    items: [
      { label: "Research studio", icon: Globe2 },
      { label: "Memory", icon: BrainCircuit },
      { label: "Activity", icon: Activity },
    ],
  },
];


// ==========================================
// AUTHENTICATION PAGE
// ==========================================

function AuthPage({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const isSignup = mode === "signup";

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setError("");
    setPassword("");
    setConfirmPassword("");
    setShowPassword(false);
    setShowConfirmPassword(false);
  };

  const submit = async (e) => {
    e.preventDefault();
    setError("");

    const cleanEmail = email.trim().toLowerCase();

    if (!cleanEmail || !password) {
      setError("Please enter your email address and password.");
      return;
    }

    if (password.length < 12 && isSignup) {
      setError("Your password must contain at least 12 characters.");
      return;
    }

    if (password.length > 128) {
      setError("Password cannot exceed 128 characters.");
      return;
    }

    if (isSignup && password !== confirmPassword) {
      setError("Your passwords do not match.");
      return;
    }

    setLoading(true);

    try {
      const endpoint = isSignup ? "/auth/signup" : "/auth/login";

      const response = await api.post(endpoint, {
        email: cleanEmail,
        password,
      });

      const { access_token, user } = response.data;

      if (!access_token || !user?.user_id) {
        throw new Error("The authentication response was incomplete.");
      }

      setAuthToken(access_token);

      localStorage.setItem(
        AUTH_USER_KEY,
        JSON.stringify(user)
      );

      onAuthenticated(user);

    } catch (err) {
      const detail = err.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : Array.isArray(detail)
            ? detail.map((item) => item.msg).join(" ")
            : err.message || "Authentication failed. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="auth-screen">
      <div className="auth-container">

        <div className="auth-brand">
          <img
            src="/klyrith-logo.png"
            alt="Klyrith AI"
            className="auth-brand-logo"
          />

          <div>
            <strong>KLYRITH</strong>
            <span>INTELLIGENCE STUDIO</span>
          </div>
        </div>

        <div className="auth-card">
          <div className="auth-heading">
            <span className="section-eyebrow">
              YOUR PERSONAL INTELLIGENCE SPACE
            </span>

            <h1>
              {isSignup ? (
                <>Create your <em>account.</em></>
              ) : (
                <>Welcome <em>back.</em></>
              )}
            </h1>

            <p>
              {isSignup
                ? "Create your private workspace and start exploring with Klyrith."
                : "Sign in to continue to your personal Klyrith workspace."}
            </p>
          </div>

          <div className="auth-tabs">
            <button
              type="button"
              className={!isSignup ? "active" : ""}
              onClick={() => switchMode("login")}
              disabled={loading}
            >
              Sign in
            </button>

            <button
              type="button"
              className={isSignup ? "active" : ""}
              onClick={() => switchMode("signup")}
              disabled={loading}
            >
              Create account
            </button>
          </div>

          <form onSubmit={submit} className="auth-form">
            <label htmlFor="auth-email">Email address</label>

            <div className="auth-input-wrap">
              <Mail size={17} />
              <input
                id="auth-email"
                type="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
                maxLength={320}
                required
                disabled={loading}
              />
            </div>

            <label htmlFor="auth-password">Password</label>

            <div className="auth-input-wrap">
              <Lock size={17} />
              <input
                id="auth-password"
                type={showPassword ? "text" : "password"}
                placeholder={
                  isSignup
                    ? "At least 12 characters"
                    : "Enter your password"
                }
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={
                  isSignup ? "new-password" : "current-password"
                }
                minLength={isSignup ? 12 : undefined}
                maxLength={128}
                required
                disabled={loading}
              />

              <button
                type="button"
                className="auth-password-toggle"
                onClick={() => setShowPassword((previous) => !previous)}
                title={showPassword ? "Hide password" : "Show password"}
                aria-label={showPassword ? "Hide password" : "Show password"}
                disabled={loading}
              >
                {showPassword
                  ? <EyeOff size={17} />
                  : <Eye size={17} />}
              </button>
            </div>

            {isSignup && (
              <>
                <label htmlFor="auth-confirm-password">
                  Confirm password
                </label>

                <div className="auth-input-wrap">
                  <Lock size={17} />
                  <input
                    id="auth-confirm-password"
                    type={showConfirmPassword ? "text" : "password"}
                    placeholder="Enter your password again"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    autoComplete="new-password"
                    maxLength={128}
                    required
                    disabled={loading}
                  />

                  <button
                    type="button"
                    className="auth-password-toggle"
                    onClick={() =>
                      setShowConfirmPassword((previous) => !previous)
                    }
                    title={
                      showConfirmPassword
                        ? "Hide confirmation password"
                        : "Show confirmation password"
                    }
                    aria-label={
                      showConfirmPassword
                        ? "Hide confirmation password"
                        : "Show confirmation password"
                    }
                    disabled={loading}
                  >
                    {showConfirmPassword
                      ? <EyeOff size={17} />
                      : <Eye size={17} />}
                  </button>
                </div>

                <p className="auth-hint">
                  Use at least 12 characters for your password.
                </p>
              </>
            )}

            {error && (
              <div className="auth-error" role="alert">
                {error}
              </div>
            )}

            <button
              type="submit"
              className="auth-submit"
              disabled={loading}
            >
              {loading
                ? "Please wait..."
                : isSignup
                  ? "Create account"
                  : "Sign in to Klyrith"}

              {!loading && <ArrowUp size={17} />}
            </button>
          </form>

          <div className="auth-footer">
            <Sparkles size={14} />
            Your conversations and knowledge belong to your account.
          </div>
        </div>

        <p className="auth-bottom">
          KLYRITH AI · YOUR IDEAS. YOUR INTELLIGENCE.
        </p>
      </div>
    </main>
  );
}


// ==========================================
// ORB
// ==========================================

function Orb() {
  return (
    <div className="orb">
      <div className="orb-ring ring-a" />
      <div className="orb-ring ring-b" />
      <div className="orb-ring ring-c" />
      <div className="orb-center">
        <Sparkles size={27} />
      </div>
      <span className="orb-point point-a" />
      <span className="orb-point point-b" />
    </div>
  );
}


// ==========================================
// SIDEBAR
// ==========================================

function Sidebar({
  page,
  setPage,
  conversations,
  selectedId,
  onSelect,
  collapsed,
  setCollapsed,
  mobileOpen,
  setMobileOpen,
  user,
  onLogout,
}) {
  const displayName = user?.email || "My workspace";

  return (
    <>
      {mobileOpen && (
        <button
          className="mobile-scrim"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        />
      )}

      <aside
        className={`left-sidebar ${
          collapsed ? "collapsed" : ""
        } ${mobileOpen ? "mobile-open" : ""}`}
      >
        <div className="brand-row">
          <img
            src="/klyrith-logo.png"
            alt="Klyrith AI"
            className="brand-logo"
          />

          {!collapsed && (
            <div className="brand-text">
              <strong>KLYRITH</strong>
              <span>INTELLIGENCE STUDIO</span>
            </div>
          )}

          <button
            className="icon-button sidebar-collapse"
            onClick={() => {
              setCollapsed(!collapsed);
              setMobileOpen(false);
            }}
            title="Collapse sidebar"
          >
            {collapsed
              ? <ChevronRight size={17} />
              : <ChevronLeft size={17} />}
          </button>

          <button
            className="icon-button mobile-sidebar-close"
            onClick={() => setMobileOpen(false)}
            aria-label="Close sidebar"
          >
            <X size={18} />
          </button>
        </div>

        <div className="workspace-badge">
          <span className="live-dot" />
          {!collapsed && <span>PERSONAL WORKSPACE</span>}
          {!collapsed && <MoreHorizontal size={16} />}
        </div>

        <nav className="side-nav">
          {navGroups.map((group) => (
            <section className="nav-group" key={group.title}>
              {!collapsed && (
                <div className="nav-label">{group.title}</div>
              )}

              {group.items.map(({ label, icon: Icon }) => {
                const active =
                  label === page ||
                  (label === "New conversation" && page === "Chat");

                return (
                  <button
                    key={label}
                    title={collapsed ? label : undefined}
                    className={`nav-link ${active ? "active" : ""}`}
                    onClick={() => {
                      setPage(
                        label === "New conversation" ? "Chat" : label
                      );
                      setMobileOpen(false);
                    }}
                  >
                    <Icon size={18} />
                    {!collapsed && <span>{label}</span>}
                    {label === "New conversation" && !collapsed && (
                      <kbd>N</kbd>
                    )}
                  </button>
                );
              })}
            </section>
          ))}
        </nav>

        <div className="history-section">
          {!collapsed && (
            <div className="history-title">
              <span>RECENT CONVERSATIONS</span>
              <MessageSquare size={14} />
            </div>
          )}

          <div className="history-scroll">
            {conversations.map((item) => (
              <button
                key={item.id}
                title={item.title || "Untitled conversation"}
                className={`history-link ${
                  Number(selectedId) === Number(item.id) ? "selected" : ""
                }`}
                onClick={() => {
                  onSelect(item.id);
                  setMobileOpen(false);
                }}
              >
                <MessageSquare size={15} />
                {!collapsed && (
                  <span>{item.title || "Untitled conversation"}</span>
                )}
              </button>
            ))}

            {!conversations.length && !collapsed && (
              <p className="muted small">
                Your conversations will appear here.
              </p>
            )}
          </div>
        </div>

        <div className="sidebar-footer">
          <div className="workspace-card">
            <Command size={16} />
            {!collapsed && (
              <>
                <span>Your ideas. Your intelligence.</span>
                <div className="mini-bars">
                  <i /><i /><i /><i /><i />
                </div>
              </>
            )}
          </div>

          <button
            className={`nav-link ${page === "Settings" ? "active" : ""}`}
            onClick={() => setPage("Settings")}
            title="Settings"
          >
            <Settings2 size={18} />
            {!collapsed && <span>Settings</span>}
          </button>

          <div className="profile">
            <div className="profile-avatar">
              {displayName.charAt(0).toUpperCase()}
            </div>

            {!collapsed && (
              <div className="profile-details">
                <strong title={displayName}>{displayName}</strong>
                <small>Personal account</small>
              </div>
            )}

            <button
              className="icon-button profile-logout"
              onClick={onLogout}
              title="Sign out"
              aria-label="Sign out"
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}


// ==========================================
// AUDIO FILE HELPERS
// ==========================================

function getAudioFileDetails(mimeType = "") {
  const mime = mimeType.toLowerCase();

  if (mime.includes("mp4") || mime.includes("m4a")) {
    return {
      extension: "m4a",
      type: "audio/mp4",
    };
  }

  if (mime.includes("ogg")) {
    return {
      extension: "ogg",
      type: "audio/ogg",
    };
  }

  if (mime.includes("wav")) {
    return {
      extension: "wav",
      type: "audio/wav",
    };
  }

  if (mime.includes("mpeg") || mime.includes("mp3")) {
    return {
      extension: "mp3",
      type: "audio/mpeg",
    };
  }

  return {
    extension: "webm",
    type: "audio/webm",
  };
}


// ==========================================
// COMPOSER: VOICE + CAMERA + DOCUMENTS
// ==========================================

function Composer({
  onSend,
  onUpload,
  busy,
  uploading,
  uploadStatus,
  uploadError
}) {
  const [value, setValue] = useState("");
  const [dragging, setDragging] = useState(false);

  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  const [voiceStatus, setVoiceStatus] = useState("");

  const [cameraOpen, setCameraOpen] = useState(false);
  const [cameraBusy, setCameraBusy] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const [processedImage, setProcessedImage] = useState(null);
  const [imageMetadata, setImageMetadata] = useState(null);

  const fileRef = useRef(null);
  const inputRef = useRef(null);

  const mediaRecorderRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const audioChunksRef = useRef([]);
  const mountedRef = useRef(true);

  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const cameraStreamRef = useRef(null);
  const processedImageUrlRef = useRef(null);

  const stopCamera = () => {
    if (cameraStreamRef.current) {
      cameraStreamRef.current.getTracks().forEach((track) => {
        track.stop();
      });

      cameraStreamRef.current = null;
    }

    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  };

  const clearProcessedImage = () => {
    if (processedImageUrlRef.current) {
      URL.revokeObjectURL(processedImageUrlRef.current);
      processedImageUrlRef.current = null;
    }

    setProcessedImage(null);
    setImageMetadata(null);
  };

  const closeCamera = () => {
    stopCamera();
    setCameraOpen(false);
    setCameraBusy(false);
  };

  useEffect(() => {
    if (!cameraOpen || !cameraStreamRef.current || !videoRef.current) {
      return;
    }

    videoRef.current.srcObject = cameraStreamRef.current;

    videoRef.current.play().catch(() => {
      setCameraError(
        "Unable to start the camera preview. Please try again."
      );
    });
  }, [cameraOpen]);

  const stopMediaTracks = () => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => {
        track.stop();
      });

      mediaStreamRef.current = null;
    }
  };

  const cleanupRecorder = () => {
    stopMediaTracks();
    mediaRecorderRef.current = null;
    audioChunksRef.current = [];
  };

  useEffect(() => {
    mountedRef.current = true;

    return () => {
      mountedRef.current = false;

      const recorder = mediaRecorderRef.current;

      if (recorder && recorder.state !== "inactive") {
        recorder.ondataavailable = null;
        recorder.onstop = null;

        try {
          recorder.stop();
        } catch {
          // Recorder may already have stopped.
        }
      }

      stopMediaTracks();
      stopCamera();

      if (processedImageUrlRef.current) {
        URL.revokeObjectURL(processedImageUrlRef.current);
        processedImageUrlRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    if (inputRef.current) {
      inputRef.current.style.height = "auto";
      inputRef.current.style.height = `${Math.min(
        inputRef.current.scrollHeight,
        160
      )}px`;
    }
  }, [value]);

  const submit = () => {
    const text = value.trim();

    if (!text || busy || transcribing || recording) return;

    onSend(text);
    setValue("");

    if (inputRef.current) {
      inputRef.current.style.height = "auto";
    }
  };

  const attach = (file) => {
    if (file) onUpload(file);
  };

  const transcribeRecording = async (blob, mimeType) => {
    if (!blob || !blob.size) {
      if (mountedRef.current) {
        setVoiceError("The recording was empty. Please try again.");
        setVoiceStatus("");
      }
      return;
    }

    if (blob.size > 20 * 1024 * 1024) {
      if (mountedRef.current) {
        setVoiceError("Recording exceeds the 20 MB limit.");
        setVoiceStatus("");
      }
      return;
    }

    const details = getAudioFileDetails(mimeType);
    const form = new FormData();

    const audioFile = new File(
      [blob],
      `klyrith-recording.${details.extension}`,
      { type: details.type }
    );

    form.append("file", audioFile);

    if (mountedRef.current) {
      setTranscribing(true);
      setVoiceError("");
      setVoiceStatus("Transcribing your recording...");
    }

    try {
      const { data } = await api.post(
        "/voice/transcribe",
        form
      );

      const transcription = data?.transcription?.trim();

      if (!transcription) {
        throw new Error("No transcription was returned.");
      }

      if (mountedRef.current) {
        setValue((previous) =>
          previous.trim()
            ? `${previous.trim()} ${transcription}`
            : transcription
        );

        setVoiceStatus(
          `Transcription ready · ${data.language || "Language detected"}`
        );

        setVoiceError("");
      }

    } catch (error) {
      const detail = error.response?.data?.detail;

      if (mountedRef.current) {
        setVoiceError(
          typeof detail === "string"
            ? detail
            : error.message || "Unable to transcribe this recording."
        );

        setVoiceStatus("");
      }
    } finally {
      if (mountedRef.current) {
        setTranscribing(false);
      }
    }
  };

  const startRecording = async () => {
    setVoiceError("");
    setVoiceStatus("");

    if (!navigator.mediaDevices?.getUserMedia) {
      setVoiceError(
        "Microphone access is unavailable. Use localhost or HTTPS in a supported browser."
      );
      return;
    }

    if (typeof MediaRecorder === "undefined") {
      setVoiceError(
        "Your browser does not support audio recording."
      );
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });

      if (!mountedRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }

      mediaStreamRef.current = stream;
      audioChunksRef.current = [];

      const preferredTypes = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/mp4",
        "audio/ogg;codecs=opus",
      ];

      const supportedType = preferredTypes.find((type) =>
        MediaRecorder.isTypeSupported(type)
      );

      const recorder = supportedType
        ? new MediaRecorder(stream, { mimeType: supportedType })
        : new MediaRecorder(stream);

      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (event) => {
        if (event.data?.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      recorder.onerror = () => {
        if (mountedRef.current) {
          setVoiceError("An error occurred while recording audio.");
          setRecording(false);
        }

        cleanupRecorder();
      };

      recorder.onstop = async () => {
        const mimeType = recorder.mimeType || "audio/webm";

        const blob = new Blob(
          audioChunksRef.current,
          { type: mimeType }
        );

        audioChunksRef.current = [];
        stopMediaTracks();
        mediaRecorderRef.current = null;

        if (mountedRef.current) {
          setRecording(false);
          await transcribeRecording(blob, mimeType);
        }
      };

      recorder.start(1000);
      setRecording(true);
      setVoiceStatus("Recording... Click Stop when finished.");

    } catch (error) {
      cleanupRecorder();

      if (mountedRef.current) {
        if (
          error.name === "NotAllowedError" ||
          error.name === "PermissionDeniedError"
        ) {
          setVoiceError(
            "Microphone permission was denied. Allow microphone access in your browser settings."
          );
        } else if (error.name === "NotFoundError") {
          setVoiceError("No microphone was found on this device.");
        } else {
          setVoiceError(
            error.message || "Unable to start microphone recording."
          );
        }
      }
    }
  };

  const stopRecording = () => {
    const recorder = mediaRecorderRef.current;

    if (!recorder || recorder.state === "inactive") return;

    setVoiceStatus("Preparing your recording...");

    try {
      recorder.stop();
    } catch {
      setVoiceError("Unable to stop the recording.");
      setRecording(false);
      cleanupRecorder();
    }
  };

  const toggleRecording = () => {
    if (recording) {
      stopRecording();
    } else {
      startRecording();
    }
  };

  const openCamera = async () => {
    setCameraError("");
    setCameraBusy(false);

    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError(
        "Camera access is unavailable. Use localhost or HTTPS in a supported browser."
      );
      return;
    }

    try {
      stopCamera();

      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 1280 },
          height: { ideal: 960 },
        },
        audio: false,
      });

      if (!mountedRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }

      cameraStreamRef.current = stream;
      setCameraOpen(true);

    } catch (error) {
      if (!mountedRef.current) return;

      if (
        error.name === "NotAllowedError" ||
        error.name === "PermissionDeniedError"
      ) {
        setCameraError(
          "Camera permission was denied. Allow camera access in your browser settings."
        );
      } else if (error.name === "NotFoundError") {
        setCameraError("No camera was found on this device.");
      } else if (error.name === "NotReadableError") {
        setCameraError(
          "The camera is already being used by another application."
        );
      } else {
        setCameraError(
          error.message || "Unable to access the camera."
        );
      }
    }
  };

  const captureImage = async () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;

    if (!video || !canvas) {
      setCameraError("Camera preview is not ready.");
      return;
    }

    if (!video.videoWidth || !video.videoHeight) {
      setCameraError(
        "Camera is still starting. Please wait a moment and try again."
      );
      return;
    }

    setCameraBusy(true);
    setCameraError("");

    try {
      const originalWidth = video.videoWidth;
      const originalHeight = video.videoHeight;

      canvas.width = originalWidth;
      canvas.height = originalHeight;

      const context = canvas.getContext("2d");

      if (!context) {
        throw new Error("Unable to prepare the image for processing.");
      }

      context.drawImage(
        video,
        0,
        0,
        originalWidth,
        originalHeight
      );

      const imageBlob = await new Promise((resolve, reject) => {
        canvas.toBlob(
          (blob) => {
            if (blob) {
              resolve(blob);
            } else {
              reject(new Error("Unable to capture the camera image."));
            }
          },
          "image/jpeg",
          0.92
        );
      });

      if (imageBlob.size > 10 * 1024 * 1024) {
        throw new Error("Captured image exceeds the 10 MB limit.");
      }

      const form = new FormData();

      const imageFile = new File(
        [imageBlob],
        "klyrith-camera.jpg",
        { type: "image/jpeg" }
      );

      form.append("file", imageFile);

      const response = await api.post(
        "/images/process",
        form,
        {
          responseType: "blob",
        }
      );

      const processedBlob = response.data;

      if (!processedBlob || !processedBlob.size) {
        throw new Error("The image processing service returned an empty image.");
      }

      if (processedImageUrlRef.current) {
        URL.revokeObjectURL(processedImageUrlRef.current);
      }

      const imageUrl = URL.createObjectURL(processedBlob);
      processedImageUrlRef.current = imageUrl;

      const headers = response.headers || {};

      const processedWidth =
        headers["x-image-width"] ||
        headers["x-processed-width"] ||
        originalWidth;

      const processedHeight =
        headers["x-image-height"] ||
        headers["x-processed-height"] ||
        originalHeight;

      const processedSize =
        headers["x-processed-size"] ||
        processedBlob.size;

      setProcessedImage(imageUrl);

      setImageMetadata({
        originalWidth,
        originalHeight,
        processedWidth: Number(processedWidth),
        processedHeight: Number(processedHeight),
        size: processedSize,
        format: "JPEG",
      });

      closeCamera();

    } catch (error) {
      let errorMessage =
        error.message || "Unable to process the captured image.";

      if (error.response?.data instanceof Blob) {
        try {
          const errorText = await error.response.data.text();
          const errorData = JSON.parse(errorText);

          if (errorData.detail) {
            errorMessage = errorData.detail;
          }
        } catch {
          // Keep the original error message.
        }
      } else if (error.response?.data?.detail) {
        errorMessage = error.response.data.detail;
      }

      if (mountedRef.current) {
        setCameraError(errorMessage);
      }

    } finally {
      if (mountedRef.current) {
        setCameraBusy(false);
      }
    }
  };

  const retakeImage = async () => {
    clearProcessedImage();
    setCameraError("");
    await openCamera();
  };

  const removeImage = () => {
    clearProcessedImage();
    setCameraError("");
  };

  return (
    <div className="composer-dock">
      <div
        className={`composer-box ${dragging ? "dragging" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          attach(e.dataTransfer.files?.[0]);
        }}
      >
        {processedImage && (
          <div
            style={{
              padding: "12px 14px 4px",
              display: "flex",
              flexDirection: "column",
              gap: "10px",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "12px",
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "8px",
                  fontSize: "12px",
                }}
              >
                <Camera size={15} />
                <strong>OpenCV processed image</strong>
              </div>

              <button
                type="button"
                className="icon-button"
                onClick={removeImage}
                title="Remove image"
                aria-label="Remove processed image"
              >
                <X size={16} />
              </button>
            </div>

            <img
              src={processedImage}
              alt="OpenCV processed camera capture"
              style={{
                display: "block",
                width: "100%",
                maxHeight: "220px",
                objectFit: "contain",
                borderRadius: "10px",
                background: "rgba(0,0,0,0.2)",
              }}
            />

            {imageMetadata && (
              <div
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  gap: "8px 14px",
                  fontSize: "11px",
                  opacity: 0.75,
                }}
              >
                <span>
                  {imageMetadata.processedWidth} × {imageMetadata.processedHeight}
                </span>
                <span>{imageMetadata.format}</span>
                <span>
                  {(Number(imageMetadata.size) / 1024).toFixed(1)} KB
                </span>
              </div>
            )}

            <button
              type="button"
              className="tool-button"
              onClick={retakeImage}
              disabled={cameraBusy || busy}
              style={{
                alignSelf: "flex-start",
                display: "flex",
                alignItems: "center",
                gap: "7px",
              }}
            >
              <RotateCcw size={15} />
              Retake photo
            </button>
          </div>
        )}

        <textarea
          ref={inputRef}
          value={value}
          rows={1}
          placeholder="Ask Klyrith anything..."
          onChange={(e) => {
            setValue(e.target.value);
            e.target.style.height = "auto";
            e.target.style.height = `${Math.min(
              e.target.scrollHeight,
              160
            )}px`;
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
          disabled={busy || transcribing || recording}
        />

        <div className="composer-bottom">
          <div className="composer-tools">
            <input
              ref={fileRef}
              hidden
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={(e) => {
                attach(e.target.files?.[0]);
                e.target.value = "";
              }}
            />

            <button
              type="button"
              className="tool-button"
              onClick={() => fileRef.current?.click()}
              disabled={uploading || recording || transcribing}
              title="Attach a document"
            >
              <Paperclip size={16} />
              <span>{uploading ? "Uploading" : "Attach"}</span>
            </button>

            <span className="tool-divider" />

            <span className="model-indicator">
              <Sparkles size={14} /> Klyrith AI
            </span>
          </div>

          <div className="composer-actions">
            <button
              type="button"
              className="voice-button"
              onClick={openCamera}
              disabled={
                busy ||
                uploading ||
                recording ||
                transcribing ||
                cameraBusy ||
                cameraOpen
              }
              title="Capture a photo"
              aria-label="Open camera"
            >
              <Camera size={18} />
            </button>

            <button
              type="button"
              className={`voice-button ${
                recording ? "recording" : ""
              }`}
              onClick={toggleRecording}
              disabled={
                busy ||
                uploading ||
                transcribing ||
                cameraOpen ||
                cameraBusy
              }
              title={
                recording
                  ? "Stop recording"
                  : "Record a voice message"
              }
              aria-label={
                recording
                  ? "Stop voice recording"
                  : "Start voice recording"
              }
            >
              {recording
                ? <Square size={17} />
                : <Mic size={18} />}
            </button>

            <button
              type="button"
              className="send-button"
              onClick={submit}
              disabled={
                !value.trim() ||
                busy ||
                recording ||
                transcribing
              }
              title="Send message"
            >
              <ArrowUp size={19} />
            </button>
          </div>
        </div>
      </div>

      {cameraOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Camera capture"
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 10000,
            background: "rgba(0, 0, 0, 0.78)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "20px",
          }}
        >
          <div
            style={{
              width: "min(620px, 100%)",
              background: "#1c1713",
              border: "1px solid rgba(219, 177, 137, 0.2)",
              borderRadius: "16px",
              padding: "18px",
              display: "flex",
              flexDirection: "column",
              gap: "14px",
              boxShadow: "0 20px 80px rgba(0,0,0,0.5)",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "12px",
              }}
            >
              <div>
                <strong style={{ display: "block" }}>
                  Capture an image
                </strong>
                <span style={{ fontSize: "12px", opacity: 0.65 }}>
                  Take a photo for OpenCV processing.
                </span>
              </div>

              <button
                type="button"
                className="icon-button"
                onClick={closeCamera}
                disabled={cameraBusy}
                title="Close camera"
                aria-label="Close camera"
              >
                <X size={19} />
              </button>
            </div>

            <video
              ref={videoRef}
              autoPlay
              muted
              playsInline
              style={{
                display: "block",
                width: "100%",
                maxHeight: "420px",
                minHeight: "180px",
                objectFit: "contain",
                background: "#080706",
                borderRadius: "10px",
              }}
            />

            <canvas
              ref={canvasRef}
              style={{ display: "none" }}
            />

            {cameraError && (
              <p
                className="notice error"
                role="alert"
                style={{ margin: 0 }}
              >
                {cameraError}
              </p>
            )}

            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "flex-end",
                gap: "10px",
              }}
            >
              <button
                type="button"
                className="tool-button"
                onClick={closeCamera}
                disabled={cameraBusy}
              >
                Cancel
              </button>

              <button
                type="button"
                className="send-button"
                onClick={captureImage}
                disabled={cameraBusy}
                title="Capture and process image"
                style={{
                  width: "auto",
                  minWidth: "125px",
                  padding: "0 16px",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "8px",
                }}
              >
                {cameraBusy ? (
                  <>
                    <LoaderCircle
                      size={16}
                      className="voice-spinner"
                    />
                    Processing
                  </>
                ) : (
                  <>
                    <Camera size={17} />
                    Capture
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {recording && (
        <p className="voice-status recording-status">
          <span className="voice-live-dot" />
          Recording in progress. Click Stop when finished.
        </p>
      )}

      {transcribing && (
        <p className="voice-status">
          <LoaderCircle size={14} className="voice-spinner" />
          Transcribing audio locally...
        </p>
      )}

      {!recording && !transcribing && voiceStatus && (
        <p className="voice-status">
          {voiceStatus}
        </p>
      )}

      {voiceError && (
        <p className="notice error" role="alert">
          {voiceError}
        </p>
      )}

      {cameraError && !cameraOpen && (
        <p className="notice error" role="alert">
          {cameraError}
        </p>
      )}

      {uploading && (
        <p className="notice">
          Uploading and indexing your document...
        </p>
      )}

      {uploadStatus && (
        <p className="notice success">{uploadStatus}</p>
      )}

      {uploadError && (
        <p className="notice error">{uploadError}</p>
      )}

      <div className="composer-hint">
        Klyrith can make mistakes. Verify important information.
        <span>ENTER TO SEND · SHIFT + ENTER FOR NEW LINE</span>
      </div>
    </div>
  );
}


// ==========================================
// MESSAGE — KLYRITH CUSTOM RESPONSE DESIGN
// ==========================================

function Message({ message }) {
  const [copied, setCopied] = useState(false);
  const isUser = message.role === "user";

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message.content || "");
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  };

  return (
    <article className={`message-row ${
      isUser ? "user-row" : "assistant-row"
    }`}>
      {!isUser && (
        <div className="assistant-avatar">
          <Sparkles size={16} />
        </div>
      )}

      <div className="message-content">
        <div className="message-heading">
          <strong>{isUser ? "You" : "Klyrith"}</strong>
          {!isUser && <span>AI ASSISTANT</span>}
        </div>

        {isUser ? (
          <div className="message-text">
            {message.content}
          </div>
        ) : (
          <ResponseRenderer content={message.content || ""} />
        )}

        {!isUser && (
          <>
            {message.sources?.length > 0 && (
              <div className="message-sources">
                <div className="source-heading">
                  <BookOpen size={14} />
                  SOURCES & REFERENCES
                </div>

                {message.sources.map((source, index) => (
                  <div className="source-chip" key={index}>
                    <span>
                      {source.reference || source.ref || `[S${index + 1}]`}
                    </span>

                    {source.url ? (
                      <a
                        href={source.url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {source.title ||
                          source.file_name ||
                          source.source ||
                          "Open source"}
                      </a>
                    ) : (
                      <span className="source-name">
                        {source.title ||
                          source.file_name ||
                          source.source ||
                          "Knowledge source"}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            )}

            <div className="message-actions">
              <button onClick={copy}>
                {copied ? <Check size={14} /> : <Copy size={14} />}
                {copied ? "Copied" : "Copy"}
              </button>
            </div>
          </>
        )}
      </div>
    </article>
  );
}


// ==========================================
// ROTATING CAPTION
// ==========================================

function RotatingCaption() {
  const captions = [
    "What would you like to figure out today?",
    "Every great idea starts with a question.",
    "Let's turn your thoughts into something meaningful.",
    "Explore. Understand. Create.",
    "Your next breakthrough could start here.",
  ];

  const [index, setIndex] = useState(0);
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    let timeoutId;

    const intervalId = setInterval(() => {
      setVisible(false);

      timeoutId = setTimeout(() => {
        setIndex((current) => (current + 1) % captions.length);
        setVisible(true);
      }, 350);
    }, 3500);

    return () => {
      clearInterval(intervalId);
      clearTimeout(timeoutId);
    };
  }, []);

  return (
    <div
      className={`rotating-caption ${
        visible ? "caption-visible" : ""
      }`}
      aria-live="polite"
    >
      {captions[index]}
    </div>
  );
}


// ==========================================
// CHAT WORKSPACE
// ==========================================

function ChatWorkspace({
  selectedId,
  initialPrompt,
  onCreated,
  onUpload,
  onMessagesChange,
  uploading,
  uploadStatus,
  uploadError,
}) {
  const [messages, setMessages] = useState([]);
  const [conversationId, setConversationId] = useState(selectedId);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [showScrollButton, setShowScrollButton] = useState(false);

  const scrollRef = useRef(null);
  const sentInitial = useRef(false);

  const scrollToBottom = (smooth = true) => {
    const el = scrollRef.current;

    if (el) {
      el.scrollTo({
        top: el.scrollHeight,
        behavior: smooth ? "smooth" : "auto",
      });
    }
  };

  useEffect(() => {
    setConversationId(selectedId);
    setError("");
    setMessages([]);
    sentInitial.current = false;

    if (selectedId == null) return;

    let cancelled = false;

    (async () => {
      setBusy(true);

      try {
        const response = await api.get(
          `/conversations/${selectedId}/messages`
        );

        const payload = response.data;
        const items = Array.isArray(payload)
          ? payload
          : payload.messages || [];

        if (!cancelled) {
          setMessages(items.map((m) => ({
            role: m.role,
            content: m.content,
            sources: m.sources || [],
            citations: m.citations || [],
          })));
        }
      } catch (e) {
        if (!cancelled) {
          setError(
            e.response?.data?.detail ||
            "Unable to load this conversation."
          );
        }
      } finally {
        if (!cancelled) setBusy(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  useEffect(() => {
    onMessagesChange(messages);
  }, [messages, onMessagesChange]);

  useEffect(() => {
    if (initialPrompt && !sentInitial.current) {
      sentInitial.current = true;
      sendMessage(initialPrompt);
    }
  }, [initialPrompt]);

  useEffect(() => {
    scrollToBottom(false);
  }, [messages, busy]);

  const sendMessage = async (text) => {
    if (!text.trim() || busy) return;

    setError("");
    setBusy(true);

    setMessages((prev) => [
      ...prev,
      { role: "user", content: text },
    ]);

    try {
      const response = await api.post("/chat", {
        message: text,
        conversation_id: conversationId,
      });

      const data = response.data;

      if (data.conversation_id) {
        setConversationId(data.conversation_id);

        if (!conversationId) {
          onCreated(data.conversation_id);
        }
      }

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer || "I couldn't generate a response.",
          sources: data.sources || [],
          citations: data.citations || [],
          generationMode: data.generation_mode,
        },
      ]);
    } catch (e) {
      setError(
        e.response?.data?.detail ||
        e.response?.data?.message ||
        e.message ||
        "Unable to reach Klyrith."
      );
    } finally {
      setBusy(false);
    }
  };

  const handleScroll = () => {
    const el = scrollRef.current;

    if (!el) return;

    setShowScrollButton(
      el.scrollHeight - el.scrollTop - el.clientHeight > 240
    );
  };

  return (
    <section className="chat-workspace">
      <div className="chat-topline">
        <div>
          <span className="section-eyebrow">INTELLIGENCE STUDIO</span>
          <h1>
            {conversationId ? "Your conversation" : "A new perspective."}
          </h1>
        </div>

        <div className="thread-tag">
          {conversationId ? `THREAD #${conversationId}` : "NEW SESSION"}
        </div>
      </div>

      <div
        className="conversation-scroll"
        ref={scrollRef}
        onScroll={handleScroll}
      >
        {messages.length === 0 && !busy && (
          <div className="chat-empty new-chat-empty">
            <div className="new-chat-orb">
              <Orb />
            </div>

            <div className="new-chat-intro">
              <span className="new-chat-eyebrow">
                YOUR SPACE TO THINK
              </span>

              <h1>
                Let's make something <span>meaningful.</span>
              </h1>

              <RotatingCaption />

              <p>
                Ask a question, explore an idea, or start building something new.
              </p>
            </div>
          </div>
        )}

        {messages.map((message, index) => (
          <Message key={index} message={message} />
        ))}

        {busy && (
          <div className="thinking-row">
            <div className="assistant-avatar">
              <Sparkles size={16} />
            </div>

            <div>
              <strong>Klyrith is thinking</strong>
              <div className="thinking-dots">
                <i /><i /><i />
              </div>
            </div>
          </div>
        )}

        {error && (
          <div className="error-banner">{error}</div>
        )}
      </div>

      {showScrollButton && (
        <button
          className="scroll-bottom-button"
          onClick={() => scrollToBottom()}
        >
          <ArrowDown size={16} /> Latest message
        </button>
      )}

      <Composer
        onSend={sendMessage}
        onUpload={onUpload}
        busy={busy}
        uploading={uploading}
        uploadStatus={uploadStatus}
        uploadError={uploadError}
      />
    </section>
  );
}


// ==========================================
// KNOWLEDGE VAULT
// ==========================================

function KnowledgeVault({
  documents,
  loading,
  onRefresh,
  onDelete,
  onUpload,
  uploading
}) {
  return (
    <section className="page-content">
      <div className="page-heading">
        <div>
          <span className="section-eyebrow">YOUR KNOWLEDGE</span>
          <h1>Knowledge <em>vault.</em></h1>
          <p>
            Your uploaded documents, ready to become part of the conversation.
          </p>
        </div>

        <button
          className="primary-button"
          onClick={onUpload}
          disabled={uploading}
        >
          <Plus size={16} />
          {uploading ? "Uploading..." : "Add document"}
        </button>
      </div>

      <div className="vault-toolbar">
        <span>
          {documents.length} DOCUMENT{documents.length === 1 ? "" : "S"}
        </span>

        <button className="subtle-button" onClick={onRefresh}>
          <Activity size={15} /> Refresh
        </button>
      </div>

      {loading ? (
        <div className="empty-state">
          Loading your knowledge vault...
        </div>
      ) : documents.length === 0 ? (
        <div className="empty-state">
          <BookOpen size={30} />
          <h2>Your vault is waiting.</h2>
          <p>Upload a PDF, DOCX, or TXT document to get started.</p>
        </div>
      ) : (
        <div className="document-grid">
          {documents.map((doc) => (
            <article
              className="document-card"
              key={doc.document_id || doc.id}
            >
              <div className="document-icon">
                <FileText size={22} />
              </div>

              <div className="document-info">
                <strong>
                  {doc.file_name ||
                    doc.filename ||
                    doc.title ||
                    `Document ${doc.id}`}
                </strong>
                <small>{doc.status || "Indexed document"}</small>
              </div>

              <button
                className="icon-button danger-hover"
                onClick={() => onDelete(doc.document_id || doc.id)}
                title="Delete document"
              >
                <Trash2 size={16} />
              </button>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}


// ==========================================
// OTHER PAGES
// ==========================================

function OtherPage({ page, conversations, onSelect }) {
  if (page === "Conversations") {
    return (
      <section className="page-content">
        <div className="page-heading">
          <div>
            <span className="section-eyebrow">YOUR WORKSPACE</span>
            <h1>Past <em>conversations.</em></h1>
            <p>
              Return to a previous thought and continue where you left off.
            </p>
          </div>
        </div>

        <div className="conversation-cards">
          {conversations.map((item) => (
            <button
              className="conversation-card"
              key={item.id}
              onClick={() => onSelect(item.id)}
            >
              <MessageSquare size={19} />
              <span>
                <strong>{item.title || "Untitled conversation"}</strong>
                <small>Conversation #{item.id}</small>
              </span>
              <ChevronRight size={17} />
            </button>
          ))}

          {!conversations.length && (
            <div className="empty-state">
              No conversations yet. Start a new one to begin.
            </div>
          )}
        </div>
      </section>
    );
  }

  const details = {
    "Research studio": [
      "Research studio.",
      "Explore topics, investigate questions, and use Klyrith's web research capabilities directly in a conversation.",
      Globe2,
    ],
    "Memory": [
      "Context that stays.",
      "Klyrith can use persistent memory to make conversations more useful over time.",
      BrainCircuit,
    ],
    "Activity": [
      "Your work in motion.",
      "Your conversations and knowledge grow as you work with Klyrith.",
      Activity,
    ],
    "Settings": [
      "Your workspace.",
      "Workspace settings and preferences will live here.",
      Settings2,
    ],
  };

  const [title, description, Icon] = details[page] || details.Settings;

  return (
    <section className="page-content other-page">
      <div className="document-icon">
        <Icon size={27} />
      </div>

      <span className="section-eyebrow">KLYRITH WORKSPACE</span>
      <h1>{title}</h1>
      <p>{description}</p>
    </section>
  );
}


// ==========================================
// CONTEXT PANEL
// ==========================================

function ContextPanel({
  open,
  setOpen,
  documents,
  messages,
  onNavigate
}) {
  const latest = [...messages].reverse().find(
    (message) => message.role === "assistant"
  );

  return (
    <aside className={`context-panel ${
      open ? "" : "context-hidden"
    }`}>
      <div className="context-heading">
        <div>
          <span className="section-eyebrow">WORKSPACE CONTEXT</span>
          <h3>At a glance</h3>
        </div>

        <button
          className="icon-button"
          onClick={() => setOpen(false)}
          title="Close panel"
        >
          <X size={17} />
        </button>
      </div>

      <div className="context-block">
        <div className="context-label">
          <BookOpen size={15} /> KNOWLEDGE VAULT
        </div>

        <div
          className="vault-document-count"
          aria-label={`${documents.length} ${
            documents.length === 1 ? "document" : "documents"
          }`}
        >
          <span className="vault-document-number">
            {documents.length}
          </span>

          <span className="vault-document-word">
            {documents.length === 1 ? "document" : "documents"}
          </span>
        </div>

        <p>
          Your indexed knowledge is available to Klyrith during relevant conversations.
        </p>

        <button
          className="text-action"
          onClick={() => onNavigate("Knowledge vault")}
        >
          Open knowledge vault <ChevronRight size={14} />
        </button>
      </div>

      <div className="context-block">
        <div className="context-label">
          <Sparkles size={15} /> LAST RESPONSE
        </div>

        {latest ? (
          <>
            <p className="context-preview">
              {(latest.content || "").slice(0, 230)}
              {(latest.content || "").length > 230 ? "…" : ""}
            </p>

            <span className="context-meta">
              {latest.sources?.length || 0} attached sources
            </span>
          </>
        ) : (
          <p>
            Sources and response details will appear here as you chat.
          </p>
        )}
      </div>

      <div className="context-block context-note">
        <Sparkles size={17} />
        <p>
          Ask questions about your documents, explore ideas, or start a research task.
        </p>
      </div>
    </aside>
  );
}


// ==========================================
// MAIN APPLICATION
// ==========================================

export default function App() {
  const [user, setUser] = useState(null);
  const [authReady, setAuthReady] = useState(false);

  const [page, setPage] = useState("Chat");
  const [selectedId, setSelectedId] = useState(null);
  const [initialPrompt, setInitialPrompt] = useState("");

  // false = initial welcome screen
  // true = user has opened New Chat or started a conversation
  const [newChatStarted, setNewChatStarted] = useState(false);

  const [conversations, setConversations] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [documentsLoading, setDocumentsLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [contextOpen, setContextOpen] = useState(true);
  const [chatMessages, setChatMessages] = useState([]);

  const hiddenFileRef = useRef(null);

  // Keep menu labels visible on phones
  useEffect(() => {
    const phone = window.matchMedia("(max-width: 700px)");
    const expand = () => { if (phone.matches) setCollapsed(false); };
    expand();
    phone.addEventListener("change", expand);
    return () => phone.removeEventListener("change", expand);
  }, [collapsed]);

  // RESTORE AUTHENTICATED SESSION

  useEffect(() => {
    let cancelled = false;

    const restoreSession = async () => {
      const token = getAuthToken();

      if (!token) {
        if (!cancelled) setAuthReady(true);
        return;
      }

      try {
        const response = await api.get("/auth/me");
        const authenticatedUser = response.data.user;

        if (!authenticatedUser?.user_id) {
          throw new Error("Invalid account response.");
        }

        localStorage.setItem(
          AUTH_USER_KEY,
          JSON.stringify(authenticatedUser)
        );

        if (!cancelled) setUser(authenticatedUser);

      } catch {
        clearAuthSession();
        if (!cancelled) setUser(null);
      } finally {
        if (!cancelled) setAuthReady(true);
      }
    };

    restoreSession();

    return () => {
      cancelled = true;
    };
  }, []);

  // HANDLE EXPIRED AUTHENTICATION

  useEffect(() => {
    const handleUnauthorized = () => {
      clearAuthSession();

      setUser(null);
      setConversations([]);
      setDocuments([]);
      setSelectedId(null);
      setChatMessages([]);
      setInitialPrompt("");
      setNewChatStarted(false);
      setPage("Chat");
      setUploadStatus("");
      setUploadError("");
    };

    window.addEventListener(
      "klyrith:unauthorized",
      handleUnauthorized
    );

    return () => {
      window.removeEventListener(
        "klyrith:unauthorized",
        handleUnauthorized
      );
    };
  }, []);

  // LOGIN / SIGNUP SUCCESS

  const handleAuthenticated = (authenticatedUser) => {
    setUser(authenticatedUser);
    setPage("Chat");
    setSelectedId(null);
    setInitialPrompt("");
    setNewChatStarted(false);
    setConversations([]);
    setDocuments([]);
    setChatMessages([]);
    setUploadStatus("");
    setUploadError("");
  };

  // LOGOUT

  const logout = () => {
    clearAuthSession();

    setUser(null);
    setConversations([]);
    setDocuments([]);
    setSelectedId(null);
    setInitialPrompt("");
    setNewChatStarted(false);
    setChatMessages([]);
    setPage("Chat");
    setUploadStatus("");
    setUploadError("");
  };

  // LOAD CONVERSATIONS

  const loadConversations = useCallback(async () => {
    if (!user) return;

    try {
      const { data } = await api.get("/conversations");

      setConversations(
        Array.isArray(data)
          ? data
          : data.conversations || []
      );
    } catch (e) {
      console.error("Conversation loading failed:", e);
    }
  }, [user]);

  // LOAD DOCUMENTS

  const loadDocuments = useCallback(async () => {
    if (!user) return;

    setDocumentsLoading(true);

    try {
      const { data } = await api.get("/documents");

      setDocuments(
        Array.isArray(data)
          ? data
          : data.documents || []
      );
    } catch (e) {
      console.error("Document loading failed:", e);
    } finally {
      setDocumentsLoading(false);
    }
  }, [user]);

  // INITIAL DASHBOARD DATA

  useEffect(() => {
    if (!user) return;

    loadConversations();
    loadDocuments();
  }, [user, loadConversations, loadDocuments]);

  // NAVIGATION

  const startNew = () => {
    setSelectedId(null);
    setInitialPrompt("");
    setChatMessages([]);
    setNewChatStarted(true);
    setPage("Chat");
  };

  const startPrompt = (prompt) => {
    setSelectedId(null);
    setChatMessages([]);
    setInitialPrompt(prompt);
    setNewChatStarted(true);
    setPage("Chat");
  };

  const selectConversation = (id) => {
    setSelectedId(id);
    setInitialPrompt("");
    setChatMessages([]);
    setNewChatStarted(true);
    setPage("Chat");
  };

  // DOCUMENT UPLOAD

  const uploadDocument = async (file) => {
    if (!file || !user) return;

    setUploadStatus("");
    setUploadError("");

    const ext = file.name.split(".").pop()?.toLowerCase();

    if (!["pdf", "docx", "txt"].includes(ext)) {
      setUploadError(
        "Please select a PDF, DOCX, or TXT file."
      );
      return;
    }

    if (!file.size || file.size > 20 * 1024 * 1024) {
      setUploadError(
        file.size
          ? "Maximum upload size is 20 MB."
          : "The selected file is empty."
      );
      return;
    }

    const form = new FormData();
    form.append("file", file);

    setUploading(true);

    try {
      const { data } = await api.post(
        "/documents/upload",
        form
      );

      setUploadStatus(
        data?.message ||
        `${file.name} uploaded and indexed successfully.`
      );

      await loadDocuments();

    } catch (e) {
      setUploadError(
        e.response?.data?.detail ||
        e.message ||
        "Upload failed."
      );
    } finally {
      setUploading(false);
    }
  };

  // DOCUMENT DELETION

  const deleteDocument = async (id) => {
    if (!window.confirm(
      "Delete this document and its indexed content?"
    )) {
      return;
    }

    try {
      await api.delete(`/documents/${id}`);
      await loadDocuments();

    } catch (e) {
      setUploadError(
        e.response?.data?.detail ||
        "Unable to delete this document."
      );
    }
  };

  // GENERAL NAVIGATION

  const navigate = (target) => {
    if (target === "Chat") {
      startNew();
    } else {
      setPage(target);
    }
  };

  // CONVERSATION CREATED

  const handleCreated = (id) => {
    setSelectedId(id);
    setInitialPrompt("");
    loadConversations();
  };

  // AUTHENTICATION LOADING

  if (!authReady) {
    return (
      <main className="auth-screen">
        <div className="auth-loading">
          <img
            src="/klyrith-logo.png"
            alt="Klyrith AI"
            className="auth-brand-logo"
          />

          <Sparkles size={20} />
          <p>Preparing your Klyrith workspace...</p>
        </div>
      </main>
    );
  }

  // SHOW LOGIN / SIGNUP

  if (!user) {
    return (
      <AuthPage onAuthenticated={handleAuthenticated} />
    );
  }

  // AUTHENTICATED DASHBOARD

  const pageTitle = page === "Chat"
    ? (selectedId ? "CONVERSATION" : "NEW SESSION")
    : page.toUpperCase();

  return (
    <div className={`app-shell ${
      collapsed ? "sidebar-collapsed" : ""
    }`}>
      <Sidebar
        page={page}
        setPage={navigate}
        conversations={conversations}
        selectedId={selectedId}
        onSelect={selectConversation}
        collapsed={collapsed}
        setCollapsed={setCollapsed}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
        user={user}
        onLogout={logout}
      />

      <main className="main-area">
        <header className="topbar">
          <button
            className="icon-button mobile-menu"
            onClick={() => setMobileOpen(true)}
          >
            <Menu size={20} />
          </button>

          <div className="breadcrumb">
            <span>KLYRITH</span>
            <i>/</i>
            <strong>{pageTitle}</strong>
          </div>

          <div className="topbar-actions">
            <span className="connection-state">
              <i /> SYSTEM READY
            </span>

            <button
              className="icon-button context-toggle"
              onClick={() => setContextOpen(!contextOpen)}
              title="Toggle context panel"
            >
              <PanelRight size={18} />
            </button>

            <button
              className="new-chat-button"
              onClick={startNew}
            >
              <Plus size={16} />
              <span>New chat</span>
            </button>
          </div>
        </header>

        {page === "Chat" ? (
          selectedId == null &&
          !initialPrompt &&
          !newChatStarted ? (
            <section className="welcome-layout">
              <div className="welcome-copy">
                <span className="section-eyebrow">
                  A NEW KIND OF THINKING SPACE
                </span>

                <h1>
                  Think beyond<br />
                  <em>the obvious.</em>
                </h1>

                <p>
                  Bring your questions, knowledge and ideas together.
                  Discover connections and turn information into understanding.
                </p>

                <div className="welcome-divider">
                  <span /> YOUR INTELLIGENCE, EXPANDED.
                </div>
              </div>

              <Orb />

              <div className="welcome-suggestions">
                {[
                  [
                    "01",
                    "Explore an idea",
                    "Unpack a complex concept and discover new connections.",
                    "Help me explore an interesting idea.",
                  ],
                  [
                    "02",
                    "Research deeply",
                    "Investigate a topic and organize useful findings.",
                    "Research a topic in depth and summarize the findings.",
                  ],
                  [
                    "03",
                    "Understand a document",
                    "Find meaning and insights in your knowledge.",
                    "Help me understand my uploaded documents.",
                  ],
                ].map(([n, title, description, prompt]) => (
                  <button
                    className="suggestion-card"
                    key={n}
                    onClick={() => startPrompt(prompt)}
                  >
                    <span>{n}</span>
                    <strong>{title}</strong>
                    <p>{description}</p>
                    <ArrowUp size={15} />
                  </button>
                ))}
              </div>

              <div className="welcome-composer">
                <Composer
                  onSend={startPrompt}
                  onUpload={uploadDocument}
                  busy={false}
                  uploading={uploading}
                  uploadStatus={uploadStatus}
                  uploadError={uploadError}
                />
              </div>
            </section>
          ) : (
            <ChatWorkspace
              key={selectedId ?? "new-chat"}
              selectedId={selectedId}
              initialPrompt={initialPrompt}
              onCreated={handleCreated}
              onUpload={uploadDocument}
              onMessagesChange={setChatMessages}
              uploading={uploading}
              uploadStatus={uploadStatus}
              uploadError={uploadError}
            />
          )
        ) : page === "Knowledge vault" ? (
          <KnowledgeVault
            documents={documents}
            loading={documentsLoading}
            onRefresh={loadDocuments}
            onDelete={deleteDocument}
            onUpload={() => hiddenFileRef.current?.click()}
            uploading={uploading}
          />
        ) : (
          <OtherPage
            page={page}
            conversations={conversations}
            onSelect={selectConversation}
          />
        )}
      </main>

      <ContextPanel
        open={contextOpen}
        setOpen={setContextOpen}
        documents={documents}
        messages={chatMessages}
        onNavigate={navigate}
      />

      <input
        ref={hiddenFileRef}
        hidden
        type="file"
        accept=".pdf,.docx,.txt"
        onChange={(e) => {
          uploadDocument(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
    </div>
  );
}
