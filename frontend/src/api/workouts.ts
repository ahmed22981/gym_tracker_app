import {api} from "./client";

import type {
  Exercise,
  WorkoutSession,
  WorkoutLog,
  CreateSessionPayload,
  CreateLogPayload,
  UpdateLogPayload,
  RoutineTemplate,
  CreateTemplatePayload,
  ExerciseProgress,
} from "../types";

//  GET Requests

export const getExercises = () =>
  api.get<Exercise[]>("/exercises/").then((r) => r.data);

export const getExercise = (id: string) =>
  api.get<Exercise>(`/exercises/${id}/`).then((r) => r.data);

export const getSessions = () =>
  api.get<WorkoutSession[]>("/sessions/").then((r) => r.data);

export const getSession = (id: string) =>
  api.get<WorkoutSession>(`/sessions/${id}/`).then((r) => r.data);

export const getTemplates = () =>
  api.get<RoutineTemplate[]>("/templates/").then((r) => r.data);

export const getTemplate = (id: string) =>
  api.get<RoutineTemplate>(`/templates/${id}/`).then((r) => r.data);

export const getHeatmapData = () =>
  api.get<Record<string, number>>("/analytics/heatmap/").then((r) => r.data);

export const getExerciseProgress = (id: string) =>
  api.get<ExerciseProgress[]>(`/exercises/${id}/progress/`).then((r) => r.data);

//  POST Requests

export const createExercise = async (data: FormData) => {
  if (!navigator.onLine) {
    throw new Error("Cannot upload exercise while offline.");
  }

  const response = await api.post<Exercise>("/exercises/", data, {
    headers: {"Content-Type": "multipart/form-data"},
  });

  return response.data;
};

export const createSession = (data: CreateSessionPayload) =>
  api.post<WorkoutSession>("/sessions/", data).then((r) => r.data);

export const createLog = (data: CreateLogPayload) =>
  api.post<WorkoutLog>("/logs/", data).then((r) => r.data);

export const createTemplate = (data: CreateTemplatePayload) =>
  api.post<RoutineTemplate>("/templates/", data).then((r) => r.data);

export const startTemplateSession = (id: string) =>
  api.post<WorkoutSession>(`/templates/${id}/start/`).then((r) => r.data);

//  PATCH Requests

export const updateLog = (id: string, data: UpdateLogPayload) =>
  api.patch<WorkoutLog>(`/logs/${id}/`, data).then((r) => r.data);

//  DELETE Requests

export const deleteExercise = (id: string) =>
  api.delete(`/exercises/${id}/`).then((r) => r.data);

export const deleteSession = (id: string) =>
  api.delete(`/sessions/${id}/`).then((r) => r.data);

export const deleteLog = (id: string) =>
  api.delete(`/logs/${id}/`).then((r) => r.data);

export const deleteTemplate = (id: string) =>
  api.delete(`/templates/${id}/`).then((r) => r.data);
