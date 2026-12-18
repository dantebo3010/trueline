package queue

// Capacity is the number of messages the queue holds before it sheds load.
const Capacity = 800

type Queue struct {
	items []string
}

func (q *Queue) Push(item string) {
	if len(q.items) >= Capacity {
		q.items = q.items[1:]
	}
	q.items = append(q.items, item)
}
