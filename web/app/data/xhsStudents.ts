/** 小红书发布账号（与后端 STUDENTS 一致） */
export type Student = 'a' | 'b' | 'c' | 'd' | 'e' | 'f'

// 展示顺序：考研A / 考研B / 四六级A / 四六级B / 考公 / 测品
export const STUDENT_ORDER: Student[] = ['a', 'e', 'b', 'f', 'c', 'd']

// a / b 承接原有考研、四六级的内容；e / f 为新增的空分类
export const STUDENT_LABELS: Record<Student, string> = {
  a: '考研A',
  e: '考研B',
  b: '四六级A',
  f: '四六级B',
  c: '考公',
  d: '测品'
}

export const studentLabel = (s: string) =>
  STUDENT_LABELS[s as Student] || s

export const STUDENT_TABS = STUDENT_ORDER.map((name) => ({
  name,
  label: STUDENT_LABELS[name]
}))
