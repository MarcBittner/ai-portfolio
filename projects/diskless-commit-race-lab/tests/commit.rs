use racelab::commit::{Answer, Append, Batch, Entry, Rules, Step, View, seq_add};

fn b(producer: i64, seq: i32, count: i32) -> Batch {
    Batch {
        partition: 0,
        producer,
        epoch: 0,
        seq,
        count,
        at: 0,
        len: 0,
    }
}

/// Runs one upload against the view until it is answered, with no other engine in between.
fn add(view: &mut View, engine: u8, object: u64, batches: Vec<Batch>) -> Vec<Answer> {
    let mut a = Append::new(engine, object, batches);
    a.uploaded();
    a.read(view, Rules::ALL, || unreachable!());
    if a.step == Step::Put {
        view.apply(&a.entry());
        a.put(true);
    }
    a.answers.into_iter().map(Option::unwrap).collect()
}

fn view() -> View {
    View::new(0, Rules::ALL)
}

#[test]
fn offsets_follow_each_other_inside_an_upload_and_across_uploads() {
    let mut v = view();
    assert_eq!(
        add(&mut v, 0, 1, vec![b(1, 0, 3), b(2, 0, 2), b(1, 3, 4)]),
        [Answer::At(0), Answer::At(3), Answer::At(5)]
    );
    assert_eq!(add(&mut v, 1, 2, vec![b(2, 2, 1)]), [Answer::At(9)]);
    assert_eq!(v.next_offset(0), 10);
    assert_eq!(v.find(0, 4).map(|s| (s.base, s.object)), Some((3, 1)));
    assert!(v.find(0, 10).is_none());
}

#[test]
fn a_repeat_gets_its_first_offset_and_a_gap_is_refused() {
    let mut v = view();
    add(&mut v, 0, 1, vec![b(1, 0, 3), b(1, 3, 3)]);
    assert_eq!(add(&mut v, 1, 2, vec![b(1, 0, 3), b(1, 6, 3)]), [Answer::At(0), Answer::At(6)]);
    assert_eq!(add(&mut v, 1, 3, vec![b(1, 12, 3)]), [Answer::Gap]);
    assert_eq!(add(&mut v, 1, 4, vec![b(9, 5, 1)]), [Answer::Gap], "a producer nobody knows starts at 0");
}

#[test]
fn a_repeat_inside_one_upload_is_stored_once() {
    let mut v = view();
    assert_eq!(add(&mut v, 0, 1, vec![b(1, 0, 3), b(1, 0, 3)]), [Answer::At(0), Answer::At(0)]);
    assert_eq!(v.next_offset(0), 3);
}

#[test]
fn only_the_last_five_batches_keep_their_offset() {
    let mut v = view();
    add(&mut v, 0, 1, (0..6).map(|i| b(1, i, 1)).collect());
    assert_eq!(add(&mut v, 0, 2, vec![b(1, 0, 1), b(1, 1, 1)]), [Answer::Repeated, Answer::At(1)]);
}

#[test]
fn sequences_start_again_after_the_largest_number() {
    assert_eq!(seq_add(i32::MAX, 1), 0);
    assert_eq!(seq_add(i32::MAX - 1, 3), 1);
    let mut v = view();
    let near = Entry::Add {
        object: 1,
        engine: 0,
        placed: vec![racelab::commit::Placed {
            batch: b(1, i32::MAX - 1, 3),
            base: 0,
        }],
    };
    v.apply(&near);
    assert_eq!(add(&mut v, 0, 2, vec![b(1, i32::MAX - 1, 3), b(1, 1, 2)]), [Answer::At(0), Answer::At(3)]);
}

#[test]
fn an_older_epoch_is_fenced_and_a_newer_one_starts_at_zero() {
    let mut v = view();
    let e = |epoch, seq| Batch { epoch, ..b(1, seq, 1) };
    assert_eq!(
        add(&mut v, 0, 1, vec![e(1, 0), e(0, 1), e(2, 5), e(2, 0)]),
        [Answer::At(0), Answer::Fenced, Answer::Gap, Answer::At(1)]
    );
}

#[test]
fn a_lost_answer_is_settled_by_reading_the_log_even_without_a_sequence() {
    let mut v = view();
    let mut a = Append::new(0, 1, vec![b(-1, -1, 2)]);
    a.uploaded();
    a.read(&v, Rules::ALL, || unreachable!());
    v.apply(&a.entry());
    a.put(false);
    a.read(&v, Rules::ALL, || unreachable!());
    assert_eq!((a.step, a.answers[0]), (Step::Reply, Some(Answer::At(0))));
}

#[test]
fn a_barred_upload_is_uploaded_again_under_a_new_name() {
    let mut v = view();
    let mut a = Append::new(0, 1, vec![b(1, 0, 2)]);
    a.uploaded();
    v.apply(&Entry::Bar { object: 1 });
    a.read(&v, Rules::ALL, || 7);
    assert_eq!((a.step, a.object), (Step::Upload, 7));
    a.uploaded();
    a.read(&v, Rules::ALL, || unreachable!());
    assert_eq!((a.step, a.number), (Step::Put, 1));
}
