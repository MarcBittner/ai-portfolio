class WorkflowController < ApplicationController
  SAMPLE = "Debug the export for ana.ruiz@example.com.\nDeploy script has AWS_KEY=AKIAIOSFODNN7EXAMPLE\nTest card 4111 1111 1111 1111".freeze

  def show
    @text = SAMPLE
    load_files
  end

  def scan
    @text = params[:text].to_s.first(4000)
    @findings = SensitiveGuard.scan(@text)
    @verdict = SensitiveGuard.verdict(@text)
    @redacted = SensitiveGuard.redact(@text)
    load_files
    render :show
  end

  private

  def load_files
    root = Rails.root.join("workflow").to_s
    @files = Dir.glob("#{root}/**/*", File::FNM_DOTMATCH).select { |f| File.file?(f) }.sort.map { |f| [f.delete_prefix("#{root}/"), File.read(f)] }
  end
end
