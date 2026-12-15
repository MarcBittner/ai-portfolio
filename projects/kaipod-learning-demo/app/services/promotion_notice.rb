module PromotionNotice
  INSTRUCTION = "You write a short, warm notice from a microschool director to a family whose child has been offered a seat. " \
                "Use only the names given. Do not use digits. Reply with the notice only.".freeze

  module_function

  def facts(entry)
    "Student: #{entry.student.name.split.first}. Family: #{entry.family.name}. Class: #{entry.cohort.name}. A seat has opened and this family is next on the waitlist."
  end

  def template(entry)
    "Dear #{entry.family.name} family, a seat has opened in #{entry.cohort.name} and #{entry.student.name.split.first} is next on our waitlist. " \
      "Please reply to confirm the seat within three days. Warmly, #{School.actor}"
  end

  def acceptable?(text, entry)
    text.present? && text.length <= 600 && text.include?(entry.student.name.split.first) && text.scan(/\d+/).empty?
  end
end
