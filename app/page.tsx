"use client";

import { useEffect, useRef, useState } from "react";
import {
  Activity, AudioWaveform, Bell, Clapperboard, CloudUpload, Film,
  FolderOpen, Home, Link2, Menu, Plus, Search, Settings2, Sparkles,
  Subtitles, WandSparkles, X, Download, RefreshCw,
} from "lucide-react";

type Clip = {
  start?: number;
  end?: number;
  file?: string;
  captions_srt?: string;
  captions_vtt?: string;
  score?: number;
};
type Project = {
  id: string;
  title: string;
  source: string;
  status: "Queued" | "Processing" | "Ready" | "Failed";
  clips: Clip[];
  date: string;
  error?: string;
};

const initialProjects: Project[] = [];

function previewUrl(id: string, filename: string) {\n  return `/api/jobs/${id}/preview/${encodeURIComponent(filename)}`;\n}\n\nfunction fileUrl(id: string, filename: string) {
  return `/api/jobs/${id}/files/${encodeURIComponent(filename)}`;
}

export default function HomePage() {
  const [projects, setProjects] = useState<Project[]>(initialProjects);
  const [query, setQuery] = useState("");
  const [toast, setToast] = useState("");
  const [nav, setNav] = useState("Overview");
  const [menu, setMenu] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [model, setModel] = useState("base");
  const [top, setTop] = useState("5");
  const fileRef = useRef<HTMLInputElement>(null);

  async function uploadVideo(file: File) {
    if (!file.type.startsWith("video/")) {
      setToast("Please choose a video file.");
      return;
    }
    setUploading(true);
    setToast("Uploading video securely…");
    const form = new FormData();
    form.append("video", file);
    form.append("model", model);
    form.append("top", top);
    try {
      const response = await fetch("/api/jobs", { method: "POST", body: form });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || data.detail || "Upload failed.");
      const project: Project = {
        id: data.id,
        title: file.name.replace(/\.[^.]+$/, ""),
        source: `Video upload · ${Math.round(data.duration_seconds / 60)} min`,
        status: "Queued",
        clips: [],
        date: "Just now",
      };
      setProjects((current) => [project, ...current]);
      setToast("Upload complete. Clipper has queued your video.");
    } catch (error) {
      setToast(error instanceof Error ? error.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  useEffect(() => {
    const active = projects.filter((project) =>
      project.status === "Queued" || project.status === "Processing",
    );
    if (!active.length) return;
    const timer = window.setInterval(async () => {
      const updates = await Promise.all(active.map(async (project) => {
        try {
          const response = await fetch(`/api/jobs/${project.id}`, { cache: "no-store" });
          const data = await response.json();
          if (!response.ok) throw new Error(data.error || data.detail || "Status unavailable");
          const status = data.status === "completed" ? "Ready"
            : data.status === "failed" ? "Failed"
            : data.status === "processing" ? "Processing" : "Queued";
          return {
            id: project.id,
            status,
            clips: data.report?.clips || project.clips,
            error: data.error || undefined,
          } as const;
        } catch {
          return null;
        }
      }));
      setProjects((current) => current.map((project) => {
        const update = updates.find((item) => item?.id === project.id);
        return update ? { ...project, ...update } : project;
      }));
    }, 3000);
    return () => window.clearInterval(timer);
  }, [projects]);

  const filtered = projects.filter((project) =>
    (project.title + " " + project.source).toLowerCase().includes(query.toLowerCase()),
  );
  const navs = [
    ["Overview", Home], ["My projects", FolderOpen], ["AI clips", Clapperboard],
    ["Caption studio", Subtitles], ["AI highlights", WandSparkles], ["Analytics", Activity],
  ] as const;

  return (
    <main className="shell">
      <aside className={menu ? "sidebar open" : "sidebar"}>
        <div className="brand"><span className="brand-icon"><AudioWaveform /></span>clipper
          <button className="close" onClick={() => setMenu(false)}><X /></button>
        </div>
        <div className="workspace"><b>Creator workspace</b><small>Free development preview</small></div>
        <label className="nav-label">WORKSPACE</label>
        {navs.map(([name, Icon]) => (
          <button key={name} onClick={() => { setNav(name); setMenu(false); }}
            className={nav === name ? "nav active" : "nav"}><Icon size={17} />{name}</button>
        ))}
        <div className="side-bottom">
          <div className="plan"><Sparkles size={18} /><b>Clipper Studio</b>
            <p>Turn long videos into short clips, with captions ready to export.</p></div>
          <button className="nav"><Settings2 size={17} />Settings</button>
        </div>
      </aside>

      <section className="main">
        <header>
          <button className="hamb" onClick={() => setMenu(true)}><Menu /></button>
          <div>Workspace <span>/</span> <b>{nav}</b></div>
          <button className="bell" onClick={() => setToast("Your workspace is up to date.")}><Bell /></button>
        </header>

        <div className="content">
          <div className="intro">
            <div><small>YOUR AI VIDEO WORKSPACE</small>
              <h1>Turn long videos into<br /><em>standout moments.</em></h1>
              <p>Upload a video. Clipper finds highlights, creates clips and prepares captions.</p>
            </div>
            <button className="primary" onClick={() => fileRef.current?.click()} disabled={uploading}>
              <Plus size={17} />{uploading ? "Uploading…" : "Create clips"}
            </button>
          </div>

          <section className="hero">
            <div>
              <span className="tag"><Sparkles size={13} /> CLIPPER STUDIO</span>
              <h2>Make every<br />moment count.</h2>
              <p>Upload long-form content and let the Clipper engine find potential highlights, render short MP4s and generate caption files.</p>
              <div className="actions">
                <button className="white" onClick={() => fileRef.current?.click()} disabled={uploading}>
                  <CloudUpload size={17} />{uploading ? "Uploading…" : "Upload a video"}
                </button>
              </div>
              <small>MP4 · MOV · WEBM · MKV · Processing requires a connected worker</small>
            </div>
            <div className="visual"><div className="screen">
              <div className="screen-top">● ● ● <span>clipper studio</span></div>
              <div className="screen-image"><div className="screen-caption">YOUR NEXT BIG IDEA</div><div className="play">▶</div></div>
              <div className="wave">{Array.from({ length: 34 }, (_, i) => <i key={i} style={{ height: (8 + (i * 17) % 20) + "px" }} />)}</div>
            </div><div className="float">✦ AI highlights</div></div>
          </section>

          <div className="section-head"><div><h3>Your workspace</h3><p>Live processing jobs and generated clips.</p></div></div>
          <div className="stats">
            <article><small>Total projects</small><strong>{projects.length.toString().padStart(2, "0")}</strong><span>Your uploaded videos</span></article>
            <article><small>Clips created</small><strong>{projects.reduce((n, p) => n + p.clips.length, 0).toString().padStart(2, "0")}</strong><span>Rendered MP4 clips</span></article>
            <article><small>In progress</small><strong>{projects.filter((p) => p.status === "Queued" || p.status === "Processing").length.toString().padStart(2, "0")}</strong><span>Queued or processing</span></article>
            <article><small>Ready</small><strong>{projects.filter((p) => p.status === "Ready").length.toString().padStart(2, "0")}</strong><span>Completed projects</span></article>
          </div>

          <section className="projects">
            <div className="projects-head">
              <div><h3>Recent projects</h3><p>Your uploaded videos and processing results.</p></div>
              <div className="search"><Search size={16} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search projects" /></div>
            </div>
            <div className="table-head"><span>PROJECT</span><span>CLIPS</span><span>STATUS</span><span>UPDATED</span></div>
            {filtered.map((project) => (
              <div className="project-row" key={project.id}>
                <div className="project-name"><span><Film size={20} /></span><div>
                  <b>{project.title}</b><small>{project.source}</small>
                  {project.error && <small className="error-text">{project.error}</small>}
                  {project.clips.map((clip, index) => (
                    <div className="clip-downloads" key={clip.file || index}>
                      <b>Clip {index + 1}</b>
                      {typeof clip.start === "number" && typeof clip.end === "number" && <span>{Math.round(clip.start)}s–{Math.round(clip.end)}s</span>}
                      {clip.file && <a href={fileUrl(project.id, clip.file)}><Download size={13} /> MP4</a>}
                      {clip.captions_srt && <a href={fileUrl(project.id, clip.captions_srt)}>SRT</a>}
                      {clip.captions_vtt && <a href={fileUrl(project.id, clip.captions_vtt)}>VTT</a>}
                      {clip.file && <video className="clip-preview" controls preload="none" src={previewUrl(project.id, clip.file)} />}
                    </div>
                  ))}
                </div></div>
                <span>{project.clips.length || "—"}</span>
                <span className={project.status === "Ready" ? "ready" : project.status === "Failed" ? "failed" : "queued"}>
                  {project.status === "Processing" && <RefreshCw size={12} className="spin" />} {project.status}
                </span>
                <small>{project.date}</small>
              </div>
            ))}
            {!filtered.length && <p className="empty">No projects yet. Upload a video to create your first clips.</p>}
          </section>
          <footer>© 2026 Clipper <span>Built for creators, teams and brands.</span></footer>
        </div>
      </section>

      <input ref={fileRef} type="file" accept="video/mp4,video/quicktime,video/webm,video/x-matroska,video/*" hidden
        onChange={(event) => { const file = event.target.files?.[0]; if (file) void uploadVideo(file); event.currentTarget.value = ""; }} />
      {toast && <button className="toast" onClick={() => setToast("")}>{toast}　✕</button>}
    </main>
  );
}
