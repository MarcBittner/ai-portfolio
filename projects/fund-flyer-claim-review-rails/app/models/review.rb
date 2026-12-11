require "digest"
require "json"
require "securerandom"

class Review < ApplicationRecord
  MAX = 300
  class Refused < StandardError; end

  before_create { self.id ||= SecureRandom.hex(6) }
  after_create { self.class.order(:created_at).limit([self.class.count - MAX, 0].max).destroy_all }

  def self.start(title, text)
    checked = Policy.check_document(text).map do |c|
      c.merge("suggestion" => c["findings"].any? ? Flyers.suggestion(c["text"]) : "", "decision" => nil)
    end
    review = new(title: title, claims: checked, audit: [])
    review.log("system", "submitted", "#{title}: #{checked.size} claims")
    checked.each do |c|
      c["findings"].each { |f| review.log("checker", "flagged", "claim #{c['n'] + 1}, rule #{f['section']} #{f['title']}") }
    end
    review.save!
    review
  end

  def self.digest(prev, event)
    Digest::SHA256.hexdigest(prev + JSON.generate(event.sort.to_h))
  end

  def self.audit_intact?(events)
    prev = ""
    events.all? do |e|
      ok = digest(prev, e.except("hash")) == e["hash"]
      prev = e["hash"]
      ok
    end
  end

  def log(actor, action, detail)
    prev = audit.last&.fetch("hash") || ""
    event = { "seq" => audit.size + 1, "at" => Time.now.utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
              "actor" => actor, "action" => action, "detail" => detail }
    self.audit = audit + [event.merge("hash" => self.class.digest(prev, event))]
  end

  def view
    h = { "id" => id, "title" => title, "status" => status, "claims" => claims, "audit" => audit,
          "audit_intact" => self.class.audit_intact?(audit) }
    h["final_text"] = final_text if final_text
    h
  end

  def flagged?(n) = n.between?(0, claims.size - 1) && claims[n]["findings"].any?

  def revised(override = {})
    claims.filter_map do |c|
      d = c["decision"]
      text = c["text"]
      text = d["text"] if d && d["action"] == "rewrite"
      text = nil if d && d["action"] == "remove"
      text = override.fetch(c["n"], text)
      text unless text.nil? || text.empty?
    end.join("\n")
  end

  def check_rewrite(n, text)
    wanted = Policy.claims(text)
    Policy.check_document(revised(n => text)).select { |c| wanted.include?(c["text"]) }.flat_map { |c| c["findings"] }
  end

  def decide!(n, action, reviewer, text: "", reason: "")
    err = with_lock { decide_locked(n, action, reviewer, text, reason) }
    raise Refused, err if err

    self
  end

  def approve!(reviewer)
    err = with_lock { approve_locked(reviewer) }
    raise Refused, err if err

    self
  end

  private

  # Refusals are returned, not raised, so the audit entry that records them is committed.
  def refuse(reviewer, action, detail, message)
    log(reviewer, action, detail)
    save!
    message
  end

  def decide_locked(n, action, reviewer, text, reason)
    return "This flyer is already signed off." unless status == "in review"
    return "Only a flagged claim needs a decision." unless flagged?(n)

    claim = claims[n]
    case action
    when "rewrite"
      return "Write the replacement wording first." if text.strip.empty?

      left = check_rewrite(n, text.strip)
      if left.any?
        why = left.map { |f| "#{f['section']} #{f['title']}" }.join(", ")
        return refuse(reviewer, "rewrite refused", "claim #{n + 1} still breaks #{why}", "The new wording still breaks: #{why}.")
      end
      claim["decision"] = { "action" => "rewrite", "text" => text.strip, "by" => reviewer }
      log(reviewer, "rewrote", "claim #{n + 1}: #{text.strip}")
    when "remove"
      claim["decision"] = { "action" => "remove", "by" => reviewer }
      log(reviewer, "removed", "claim #{n + 1}")
    when "waive"
      hard = claim["findings"].reject { |f| f["waivable"] }
      if hard.any?
        why = hard.map { |f| "#{f['section']} #{f['title']}" }.join(", ")
        return refuse(reviewer, "waiver refused", "claim #{n + 1}: #{why}", "Rule #{why} cannot be waived. Rewrite or remove the claim.")
      end
      return "A waiver needs a written reason (at least 15 characters)." if reason.strip.length < 15

      claim["decision"] = { "action" => "waive", "reason" => reason.strip, "by" => reviewer }
      log(reviewer, "waived", "claim #{n + 1}: #{reason.strip}")
    else
      return "Unknown action."
    end
    self.claims = claims.deep_dup
    save!
    nil
  end

  def approve_locked(reviewer)
    return "This flyer is already signed off." unless status == "in review"

    open_claims = claims.select { |c| c["findings"].any? && !c["decision"] }.map { |c| c["n"] + 1 }
    if open_claims.any?
      listed = open_claims.join(", ")
      return refuse(reviewer, "sign-off refused", "open claims: #{listed}", "Sign-off blocked. Claims still open: #{listed}.")
    end
    waived = claims.select { |c| c["decision"] }.flat_map do |c|
      c["findings"].map { |f| [c["decision"]["action"] == "waive", c["text"], f["rule"]] }
    end
    final = revised
    broken = Policy.check_document(final).flat_map do |c|
      c["findings"].reject { |f| waived.include?([true, c["text"], f["rule"]]) }.map { |f| "#{f['section']} #{f['title']}" }
    end
    if broken.any?
      listed = broken.uniq.sort.join(", ")
      return refuse(reviewer, "sign-off refused", "revised flyer breaks #{listed}", "Sign-off blocked. The revised flyer breaks: #{listed}.")
    end
    self.status = "approved"
    self.final_text = final
    log(reviewer, "approved", "text locked, sha256 #{Digest::SHA256.hexdigest(final)[0, 16]}")
    save!
    nil
  end
end
