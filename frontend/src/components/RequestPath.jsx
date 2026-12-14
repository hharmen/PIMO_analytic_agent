import { useId, useState } from 'react'
import { ArrowIcon, CheckIcon, CloseIcon } from './Icons'
import MarkdownMessage from './MarkdownMessage'
import { statusLabel } from '../data'
import { useInView } from '../hooks'
import './RequestPath.css'

const STAGES = [
  { title: 'Запрос', route: 'Пользователь → Core' },
  { title: 'Агент', route: 'Core → LLM → Core' },
  { title: 'Checker', route: 'Core → Checker' },
  { title: 'TLC', route: 'Checker → TLC → Core' },
  { title: 'Ответ', route: 'Core → Пользователь' },
]

const INCOMPLETE = ['MODEL_INVALID', 'ENGINE_ERROR', 'TIMEOUT', 'STATE_LIMIT_REACHED']

function TechnicalData({ label, data }) {
  if (data == null) return null
  return (
    <details className="request-path-data">
      <summary>{label}</summary>
      <pre tabIndex={0}><code>{typeof data === 'string' ? data : JSON.stringify(data, null, 2)}</code></pre>
    </details>
  )
}

export function TraceSteps({ trace, title }) {
  if (!trace?.steps?.length) return null
  return (
    <div className="request-state-path">
      <h5>{title}</h5>
      <ol aria-label={title}>
        {trace.steps.map((step, index) => (
          <li key={step.number} style={{ '--state-step': Math.min(index, 6) }}>
            <strong>{step.transition || 'Начальное состояние'}</strong>
            <dl>{Object.entries(step.state || {}).map(([name, value]) => (
              <div key={name}><dt>{name}</dt><dd>{String(value)}</dd></div>
            ))}</dl>
          </li>
        ))}
      </ol>
    </div>
  )
}

function CheckerStage({ attempt }) {
  const result = attempt?.result
  const files = (result?.results || []).filter((property) => property.artifacts)
  if (!attempt?.model) return <p>Модель в Checker не отправлялась.</p>
  return (
    <>
      <p>{result ? 'Checker вернул результат для переданной модели.' : 'Core попытался отправить модель. Ответ от Checker не получен.'}</p>
      {files.map(({ property_id: id, artifacts }) => (
        <div key={id} className="request-path-property">
          <strong>{id}</strong>
          <div className="request-path-files">
            <TechnicalData label="Показать Model.tla" data={artifacts.tla} />
            <TechnicalData label="Показать Model.cfg" data={artifacts.config} />
          </div>
        </div>
      ))}
      <TechnicalData label="Показать JSON ответа Checker" data={result} />
    </>
  )
}

function TlcStage({ result, legacy }) {
  if (!result) return <p>Вердикт TLC не получен.</p>
  const properties = result.results || []
  const started = properties.some((property) => property.artifacts?.tlc_started)
  return (
    <>
      {!started && <p>{legacy ? 'Ниже — результат из истории. Данные о запуске TLC тогда не записывались.' : 'Запуск TLC не подтверждён для этой попытки.'}</p>}
      <p><strong>{statusLabel(result.status)}</strong></p>
      {result.errors?.length > 0 && (
        <ul>{result.errors.map((error, index) => <li key={index}>{error.path && `${error.path} · `}{error.message}</li>)}</ul>
      )}
      {properties.map((property) => (
        <div key={property.property_id} className="request-path-property">
          <strong>{property.property_id} · {statusLabel(property.status)}</strong>
          <p>{property.message}</p>
          {property.statistics?.distinct_states != null && <p>Уникальных состояний: {property.statistics.distinct_states}</p>}
          <TraceSteps trace={property.counterexample} title="Контрпример от TLC" />
          <TraceSteps trace={property.witness} title="Путь к достижимому состоянию" />
        </div>
      ))}
    </>
  )
}

function ModelStage({ trace, attempt }) {
  const model = attempt?.model
  const transitions = Array.isArray(model?.transitions) ? model.transitions : []
  return (
    <>
      {trace?.llm_calls > 0 && <p>Получено ответов от LLM: {trace.llm_calls}</p>}
      {model
        ? <p>Модель <strong>{model.name || 'без названия'}</strong> · {transitions.length} переходов</p>
        : <p>{attempt ? 'Агент вызвал инструмент, но модель не прошла проверку формата.' : 'Для этого запроса модель в Checker не передавалась.'}</p>}
      {transitions.some((item) => item?.name) && (
        <ul className="request-model-transitions" aria-label="Переходы модели">
          {transitions.filter((item) => item?.name).map((item, index) => (
            <li key={index}><strong>{item.name}</strong>{item.description || item.source_ref ? <span>{item.description || item.source_ref}</span> : null}</li>
          ))}
        </ul>
      )}
      <TechnicalData label="Показать JSON модели" data={model} />
      {attempt?.tool_result?.errors?.length > 0 && <ul>{attempt.tool_result.errors.map((error, index) => <li key={index}>{error}</li>)}</ul>}
    </>
  )
}

function StageDetails({ stage, request, reply, trace, attempt }) {
  switch (stage) {
    case 0:
      return <p className="request-path-message">{request?.content || 'Исходное сообщение не найдено.'}</p>
    case 1:
      return <ModelStage trace={trace} attempt={attempt} />
    case 2:
      return <CheckerStage attempt={attempt} />
    case 3:
      return <TlcStage result={attempt?.result} legacy={!trace || attempt?.result?.results?.some((property) => !property.artifacts && property.status !== 'MODEL_INVALID')} />
    case 4:
      return (
        <>
          {reply ? <MarkdownMessage>{reply.content}</MarkdownMessage> : <p>Агент не завершил запрос. Сообщение сохранено.</p>}
          <TechnicalData label="Показать JSON результата инструмента" data={attempt?.tool_result} />
        </>
      )
  }
}

export default function RequestPath({ request, reply, checks }) {
  const [stage, setStage] = useState(null)
  const [attemptIndex, setAttemptIndex] = useState(null)
  const headingId = useId()
  const detailsId = useId()
  const [pipelineRef, pathIsVisible] = useInView()
  const trace = request?.analysis_trace
  const attempts = trace?.attempts?.length ? trace.attempts : checks.map((run) => ({ model: run.model_json, result: run.result_json }))
  const attempt = attempts[attemptIndex ?? attempts.length - 1]
  const status = attempt?.result?.status || attempt?.tool_result?.status
  const properties = attempt?.result?.results || []
  const tlcStarted = properties.some((property) => property.artifacts?.tlc_started)
  const legacyVerdict = !tlcStarted && !properties.some((property) => property.artifacts) &&
    ['PROPERTY_HOLDS', 'PROPERTY_VIOLATED', 'TIMEOUT', 'STATE_LIMIT_REACHED'].includes(status)
  const checkerState = attempt?.result ? 'done' : attempt?.model ? 'error' : 'skipped'
  const tlcState = tlcStarted || legacyVerdict ? (status === 'PROPERTY_VIOLATED' || INCOMPLETE.includes(status) ? 'error' : 'done') : 'skipped'
  const agentState = trace && !trace.llm_calls && !attempt ? (trace.failed ? 'error' : 'skipped') : 'done'
  const states = [request ? 'done' : 'skipped', agentState, checkerState, tlcState, reply ? 'done' : 'error']
  const notes = [
    request?.file ? 'Из файла' : 'Ваш текст',
    attempt?.model ? 'Модель поведения' : attempt ? 'Ошибка формата' : 'Без модели',
    attempt?.result ? 'Результат получен' : attempt?.model ? 'Нет ответа' : 'Пропущен',
    tlcState === 'skipped' ? 'Не запускался или нет данных' : statusLabel(status),
    reply ? 'Агент ответил' : 'Ошибка запроса',
  ]

  return (
    <section className="request-path" aria-labelledby={headingId}>
      <div className="request-path-heading">
        <h3 id={headingId}>Путь запроса</h3>
        {attempts.length > 1 && <label>Попытка <select value={attemptIndex ?? attempts.length - 1} onChange={(event) => setAttemptIndex(Number(event.target.value))}>
          {attempts.map((item, index) => <option key={index} value={index}>{index + 1} · {statusLabel(item.result?.status || item.tool_result?.status)}</option>)}
        </select></label>}
      </div>
      <nav ref={pipelineRef} className={`request-pipeline${pathIsVisible ? ' is-visible' : ''}`} aria-label="Граф обработки запроса">
        <ol>
          {STAGES.map(({ title }, index) => (
            <li key={title} data-state={states[index]} style={{ '--path-step': index }}>
              <button type="button" aria-expanded={stage === index} aria-controls={detailsId} onClick={() => setStage(stage === index ? null : index)}>
                <span className="request-pipeline-icon" aria-hidden="true">
                  {states[index] === 'done' ? <CheckIcon /> : states[index] === 'error' ? <CloseIcon /> : <span>–</span>}
                </span>
                <strong>{title}</strong>
                <small>{notes[index]}</small>
              </button>
              {index < STAGES.length - 1 && <ArrowIcon />}
            </li>
          ))}
        </ol>
      </nav>
      <div id={detailsId} className="request-path-detail" hidden={stage === null}>
        {stage !== null && (
          <div className="request-path-detail-content" key={`${stage}-${attemptIndex}`}>
            <h4>{STAGES[stage].route}</h4>
            <StageDetails stage={stage} request={request} reply={reply} trace={trace} attempt={attempt} />
          </div>
        )}
      </div>
    </section>
  )
}
