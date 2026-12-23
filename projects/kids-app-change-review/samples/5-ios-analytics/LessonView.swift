import SwiftUI
import FirebaseAnalytics

struct LessonView: View {
    let lesson: Lesson

    var body: some View {
        BoardView(position: lesson.position)
            .onDisappear {
                Analytics.logEvent("lesson_left", parameters: ["child": lesson.childId])
            }
    }
}
