/** 小红书发布账号（与后端 STUDENTS 一致） */
export type Student = 'a' | 'b' | 'c' | 'd'

export const STUDENT_ORDER: Student[] = ['a', 'b', 'c', 'd']

export const STUDENT_LABELS: Record<Student, string> = {
  a: '考研',
  b: '四六级',
  c: '考公',
  d: '测品'
}

export const studentLabel = (s: string) =>
  STUDENT_LABELS[s as Student] || s

export const STUDENT_TABS = STUDENT_ORDER.map((name) => ({
  name,
  label: STUDENT_LABELS[name]
}))
