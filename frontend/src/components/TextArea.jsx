import React from 'react';

export default function TextArea({ label, placeholder, value, onChange, id }) {
  return (
    <div className="field">
      <label className="label" htmlFor={id}>{label}</label>
      <textarea
        id={id}
        className="textarea"
        placeholder={placeholder}
        value={value}
        onChange={e => onChange(e.target.value)}
      />
    </div>
  );
}
