module Gate
  ROLES = { "developer" => "Developer", "maintainer" => "Maintainer", "security" => "Security engineer" }.freeze
  MIN_REASON = 20

  Refused = Class.new(StandardError)
  Rule = Struct.new(:name, :passed, :detail)

  module_function

  def rules(mr)
    failed = mr.jobs.reject { |j| j.status == "passed" }
    blocking = mr.findings.select(&:blocking?)
    have = mr.current_approvals.map(&:role)
    list = [
      Rule.new("Pipeline passed", failed.empty?,
               failed.empty? ? "All #{mr.jobs.size} jobs passed on #{mr.head_sha}." : "Failed: #{failed.map(&:name).join(', ')}."),
      Rule.new("No new critical or high findings", blocking.empty?,
               blocking.empty? ? "Nothing serious is introduced by this branch." : "#{blocking.size} to fix or dismiss."),
      approval_rule(have, "maintainer")
    ]
    list << approval_rule(have, "security") if mr.findings.any?(&:serious_and_new?)
    list
  end

  def approval_rule(have, role)
    ok = have.include?(role)
    Rule.new("#{ROLES[role]} approval", ok, ok ? "Approved for this commit." : "Waiting for a #{ROLES[role].downcase}.")
  end

  def mergeable?(mr) = mr.state == "opened" && rules(mr).all?(&:passed)

  # Every change locks the row and names the commit the person was looking at.
  def change(iid, head_sha)
    MergeRequest.transaction do
      mr = MergeRequest.lock.find_by(iid: iid) or raise Refused, "No merge request !#{iid}."
      raise Refused, "!#{iid} is already merged." unless mr.state == "opened"
      raise Refused, "The branch moved to #{mr.head_sha}. Reload and review the new commit." unless mr.head_sha == head_sha

      yield mr
      mr.reload
    end
  end

  def approve(iid, head_sha, role)
    change(iid, head_sha) do |mr|
      raise Refused, "The author's role cannot approve. Act as a maintainer or a security engineer." unless %w[maintainer security].include?(role)
      raise Refused, "Already approved by this role." if mr.current_approvals.any? { |a| a.role == role }

      mr.approvals.create!(role: role, head_sha: head_sha)
      mr.record!(ROLES[role], "approved #{head_sha}")
    end
  end

  def dismiss(iid, head_sha, role, finding_id, reason)
    change(iid, head_sha) do |mr|
      raise Refused, "Only a security engineer can dismiss a finding." unless role == "security"

      finding = mr.findings.find_by(id: finding_id) or raise Refused, "That finding is not on !#{iid}."
      reason = reason.to_s.strip
      raise Refused, "Give a reason of at least #{MIN_REASON} characters." if reason.length < MIN_REASON

      finding.update!(dismissal_reason: reason)
      mr.record!(ROLES[role], "dismissed \"#{finding.title}\": #{reason}")
    end
  end

  def push_fix(iid, head_sha, role)
    change(iid, head_sha) do |mr|
      raise Refused, "Only the developer pushes to this branch." unless role == "developer"

      new_findings = mr.findings.reject(&:on_target?)
      broken = mr.jobs.reject { |j| j.status == "passed" }
      raise Refused, "There is nothing to fix on this branch." if new_findings.empty? && broken.empty?

      sha = Digest::SHA256.hexdigest("#{mr.head_sha}fix")[0, 8]
      new_findings.each(&:destroy!)
      broken.each { |j| j.update!(status: "passed", detail: "Passed on #{sha}.") }
      dropped = mr.current_approvals.size
      mr.update!(head_sha: sha)
      mr.record!(ROLES[role], "pushed #{sha}; pipeline and scanners ran again#{dropped.positive? ? "; #{dropped} approval(s) reset" : ''}")
    end
  end

  def merge(iid, head_sha, role)
    change(iid, head_sha) do |mr|
      raise Refused, "Only a maintainer can merge." unless role == "maintainer"

      unmet = rules(mr).reject(&:passed)
      raise Refused, "Blocked: #{unmet.map(&:name).join('; ')}." if unmet.any?

      mr.findings.each { |f| TargetFinding.find_or_create_by!(fingerprint: f.fingerprint) }
      mr.update!(state: "merged")
      mr.record!(ROLES[role], "merged #{head_sha} into main")
    end
  end
end
