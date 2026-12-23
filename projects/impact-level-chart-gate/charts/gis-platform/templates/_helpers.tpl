{{- define "gis.labels" -}}
impact-level: {{ .Values.environment | quote }}
program: {{ .Values.tags.program | quote }}
task-order: {{ .Values.tags.taskOrder | quote }}
owner: {{ .Values.tags.owner | quote }}
cost-center: {{ .Values.tags.costCenter | quote }}
{{- end -}}
