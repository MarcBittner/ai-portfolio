import SwiftUI

struct LessonView: View {
    let lesson: Lesson
    let events: OwnEvents

    var body: some View {
        BoardView(position: lesson.position)
            .onDisappear {
                events.record("lesson_left", lesson: lesson.id)
            }
    }
}
