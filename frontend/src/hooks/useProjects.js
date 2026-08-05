import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import projectService from '@services/projectService'

const PROJECTS_KEY = ['projects']

/**
 * useProjects — data-fetching hook for projects using TanStack Query.
 */
export function useProjects(page = 1, pageSize = 20) {
  return useQuery({
    queryKey: [...PROJECTS_KEY, { page, pageSize }],
    queryFn: () => projectService.list(page, pageSize),
  })
}

export function useProject(id) {
  return useQuery({
    queryKey: [...PROJECTS_KEY, id],
    queryFn: () => projectService.get(id),
    enabled: Boolean(id),
  })
}

export function useCreateProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ title, description }) =>
      projectService.create(title, description),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: PROJECTS_KEY }),
  })
}

export function useUpdateProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...payload }) => projectService.update(id, payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: PROJECTS_KEY }),
  })
}

export function useDeleteProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id) => projectService.remove(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: PROJECTS_KEY }),
  })
}
