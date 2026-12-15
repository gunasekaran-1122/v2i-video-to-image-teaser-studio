import { useEffect, useState } from "react";
import { api } from "../api";
import { ErrorBox, Progress, StatusPill } from "../components/ui.jsx";
import { fmtDate, usePoll } from "../util";

// Resolve each job to the project its resource belongs to, using the existing
// projects / videos / generations endpoints. Jobs only store a resource link.
function resolveProjectName(job, projectById, videoById, generationById) {
  if (!job.resource_id) return "";
  if (job.resource_type === "video") {
    const video = videoById.get(job.resource_id);
    return projectById.get(video?.project_id)?.name || "";
  }
  if (job.resource_type === "generation") {
    const generation = generationById.get(job.resource_id);
    const video = generation && videoById.get(generation.video_id);
    return projectById.get(video?.project_id)?.name || "";
  }
  return "";
}

export default function Jobs() {
  const { data, error } = usePoll(() => api.jobs(), [], { interval: 4000 });
  const [projects, setProjects] = useState([]);
  const [videos, setVideos] = useState([]);
  const [generations, setGenerations] = useState([]);

  // Reference data is only needed to label jobs, so load it once.
  useEffect(() => {
    api.projects().then(setProjects).catch(() => setProjects([]));
    api.videos().then(setVideos).catch(() => setVideos([]));
    api.generations().then(setGenerations).catch(() => setGenerations([]));
  }, []);

  const projectById = new Map(projects.map((p) => [p.id, p]));
  const videoById = new Map(videos.map((v) => [v.id, v]));
  const generationById = new Map(generations.map((g) => [g.id, g]));

  return (
    <>
      <h1>Recent Jobs</h1><ErrorBox error={error} />
      {!data ? <p className="mut">Loading…</p> : data.length === 0 ? <p className="mut">No jobs yet.</p> : (
        <div className="card"><table><thead><tr><th>Project Name</th><th>Type</th><th>Status</th><th>Progress</th><th>Created</th><th>Error</th></tr></thead><tbody>
          {data.map((j) => {
            const projectName = resolveProjectName(j, projectById, videoById, generationById);
            return (
              <tr key={j.id}>
                <td>{projectName || <span className="mut">—</span>}</td>
                <td>{j.task_type}</td>
                <td><StatusPill status={j.status} /></td>
                <td style={{ minWidth: 120 }}><Progress value={j.progress_percentage} /></td>
                <td>{fmtDate(j.created_at)}</td>
                <td>{j.error_message || ""}</td>
              </tr>
            );
          })}
        </tbody></table></div>
      )}
    </>
  );
}
