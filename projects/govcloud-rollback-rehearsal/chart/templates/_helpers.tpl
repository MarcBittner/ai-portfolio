{{- define "hub.labels" -}}
app.kubernetes.io/part-of: indicator-hub
app.kubernetes.io/version: {{ .Values.release | quote }}
{{- end }}
{{- define "hub.role" -}}
arn:{{ .Values.partition }}:iam::{{ .Values.account }}:role
{{- end }}
